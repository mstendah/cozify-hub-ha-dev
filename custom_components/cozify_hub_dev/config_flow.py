"""Config flow: cloud login with an emailed code, hub selection, LAN discovery."""

from __future__ import annotations

import logging
import time
import uuid
from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import format_mac
from homeassistant.helpers.selector import (
    BooleanSelector,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
)
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo

from . import report
from .api import (
    AuthError,
    CannotConnect,
    CozifyCloud,
    CozifyError,
    HubClient,
    RemoteUnavailable,
    find_local_host,
    hub_mac,
    jwt_payload,
    token_expiry,
)
from .appliance import eligible_devices
from .const import (
    CLOUD_BASES,
    CONF_APPLIANCE_DEVICES,
    CONF_CLIENT_ID,
    CONF_CLOUD_BASE,
    CONF_CLOUD_TOKEN,
    CONF_EMAIL,
    CONF_ENTITY_NAMES,
    CONF_HOST,
    CONF_HUB_ID,
    CONF_HUB_KEY,
    CONF_HUB_NAME,
    CONF_INVERT_COVERS,
    CONF_PREFER_LOCAL,
    CONF_READ_ONLY,
    DOMAIN,
    NAMES_ENGLISH,
    NAMES_LANGUAGE,
)

_LOGGER = logging.getLogger(__name__)


@callback
def _use_discovered_host(hass, entry, ip: str) -> None:
    """The hub got a new address: use it now and remember it."""
    _LOGGER.info("Cozify hub %s is now at %s", entry.title, ip)
    coordinator = getattr(entry, "runtime_data", None)
    if coordinator is not None:
        coordinator.client.host = ip
        coordinator.client._local_fail_until = 0.0  # noqa: SLF001 - try the new address right away
    data = {**entry.data, CONF_HOST: ip}
    if entry.options.get(CONF_HOST):
        # A manually set address is replaced too (this reloads the entry).
        hass.config_entries.async_update_entry(entry, data=data, options={**entry.options, CONF_HOST: ip})
    else:
        hass.config_entries.async_update_entry(entry, data=data)


class CozifyHubConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._email: str | None = None
        self._token: str | None = None
        self._hubs: dict[str, str] = {}
        self._reauth_entry = None
        self._hub_id: str | None = None
        # Set when the flow was started by a hub seen on the network (DHCP).
        self._discovered: dict[str, str] | None = None

    # -- discovery -------------------------------------------------------------
    async def async_step_dhcp(self, discovery_info: DhcpServiceInfo) -> ConfigFlowResult:
        """A Cozify hub showed up on the network (hostname "Cozify <hub name>", Cozify MAC)."""
        mac = format_mac(discovery_info.macaddress).replace(":", "")
        ip = discovery_info.ip
        for entry in self._async_current_entries(include_ignore=False):
            current = entry.options.get(CONF_HOST) or entry.data.get(CONF_HOST)
            if hub_mac(entry.data.get(CONF_HUB_ID)) == mac or current == ip:
                if current != ip:
                    _use_discovered_host(self.hass, entry, ip)
                return self.async_abort(reason="already_configured")
        # One discovery card per hub; a dismissed card stays dismissed.
        await self.async_set_unique_id(f"mac-{mac}")
        self._abort_if_unique_id_configured()
        name = (discovery_info.hostname or "Cozify HUB").strip()
        self._discovered = {"host": ip, "mac": mac, "name": name}
        self.context["title_placeholders"] = {"name": name}
        return await self.async_step_discovery_confirm()

    async def async_step_discovery_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        assert self._discovered
        if user_input is not None:
            return await self.async_step_user()
        return self.async_show_form(
            step_id="discovery_confirm",
            description_placeholders={"name": self._discovered["name"], "host": self._discovered["host"]},
        )

    # -- login ---------------------------------------------------------------
    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            self._email = user_input[CONF_EMAIL].strip().lower()
            # Re-use a still valid token from an existing entry: codes are single use.
            for entry in self._async_current_entries():
                tok = entry.data.get(CONF_CLOUD_TOKEN)
                if (
                    entry.data.get(CONF_EMAIL) == self._email
                    and tok
                    and (token_expiry(tok) or 0) > time.time() + 3600
                ):
                    self._token = tok
                    return await self._after_login()
            try:
                await CozifyCloud(async_get_clientsession(self.hass)).request_login_code(self._email)
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except CozifyError:
                errors["base"] = "unknown"
            else:
                return await self.async_step_code()
        return self.async_show_form(
            step_id="user", data_schema=vol.Schema({vol.Required(CONF_EMAIL): str}), errors=errors
        )

    async def async_step_code(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                self._token = await CozifyCloud(async_get_clientsession(self.hass)).login(
                    self._email or "", user_input["code"].strip()
                )
            except AuthError:
                errors["base"] = "invalid_code"
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except CozifyError:
                errors["base"] = "unknown"
            else:
                return await self._after_login()
        return self.async_show_form(
            step_id="code", data_schema=vol.Schema({vol.Required("code"): str}), errors=errors,
            description_placeholders={"email": self._email or ""},
        )

    async def _after_login(self) -> ConfigFlowResult:
        assert self._token
        if self._reauth_entry is not None:
            return await self._finish_reauth()
        try:
            keys = await CozifyCloud(async_get_clientsession(self.hass)).hub_keys(self._token)
        except CozifyError:
            return self.async_abort(reason="cannot_connect")
        configured = {e.data.get(CONF_HUB_ID) for e in self._async_current_entries()}
        self._hubs = {
            hub_id: key for hub_id, key in keys.items() if hub_id not in configured
        }
        if not self._hubs:
            return self.async_abort(reason="no_hubs")
        if self._discovered:
            # The discovered hub is the one whose id carries its MAC address.
            match = [h for h in self._hubs if hub_mac(h) == self._discovered["mac"]]
            if len(match) == 1:
                self._hub_id = match[0]
                return await self.async_step_mode()
        if len(self._hubs) == 1:
            self._hub_id = next(iter(self._hubs))
            return await self.async_step_mode()
        return await self.async_step_hub()

    async def async_step_hub(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._hub_id = user_input[CONF_HUB_ID]
            return await self.async_step_mode()
        options = {
            hub_id: jwt_payload(key).get("hub_name") or hub_id for hub_id, key in self._hubs.items()
        }
        return self.async_show_form(
            step_id="hub", data_schema=vol.Schema({vol.Required(CONF_HUB_ID): vol.In(options)})
        )

    async def async_step_mode(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Choose read-only (default, safest) or full control."""
        assert self._hub_id
        if user_input is not None:
            return await self._create_for(self._hub_id, read_only=user_input[CONF_READ_ONLY])
        return self.async_show_form(
            step_id="mode",
            data_schema=vol.Schema({vol.Required(CONF_READ_ONLY, default=True): bool}),
        )

    async def _create_for(self, hub_id: str, read_only: bool = False) -> ConfigFlowResult:
        assert self._token
        await self.async_set_unique_id(hub_id)
        self._abort_if_unique_id_configured()
        session = async_get_clientsession(self.hass)
        cloud = CozifyCloud(session)
        key = self._hubs[hub_id]
        if self._discovered and hub_mac(hub_id) == self._discovered["mac"]:
            host = self._discovered["host"]
        else:
            host = await find_local_host(session, cloud, self._token, hub_id)
        client = HubClient(
            session, hub_id=hub_id, hub_key=key, cloud_token=self._token,
            cloud_base=CLOUD_BASES[0], host=host,
        )
        try:
            meta = await client.bootstrap()
        except RemoteUnavailable:
            return self.async_abort(reason="remote_unavailable")
        except AuthError:
            return self.async_abort(reason="invalid_auth")
        except CozifyError:
            return self.async_abort(reason="cannot_connect")
        name = meta.get("name") or jwt_payload(key).get("hub_name") or "Cozify HUB"
        return self.async_create_entry(
            title=name,
            data={
                CONF_EMAIL: self._email,
                CONF_CLOUD_TOKEN: self._token,
                CONF_CLOUD_BASE: client.cloud_base,
                CONF_HUB_ID: hub_id,
                CONF_HUB_KEY: key,
                CONF_HUB_NAME: name,
                CONF_HOST: host,
                CONF_CLIENT_ID: f"ha-{uuid.uuid4()}",
            },
            options={CONF_READ_ONLY: read_only},
        )

    # -- reauth ----------------------------------------------------------------
    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        self._reauth_entry = self._get_reauth_entry()
        self._email = entry_data.get(CONF_EMAIL)
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is None:
            return self.async_show_form(
                step_id="reauth_confirm", description_placeholders={"email": self._email or ""}
            )
        try:
            await CozifyCloud(async_get_clientsession(self.hass)).request_login_code(self._email or "")
        except CozifyError:
            return self.async_abort(reason="cannot_connect")
        return await self.async_step_code()

    async def _finish_reauth(self) -> ConfigFlowResult:
        entry = self._reauth_entry
        assert entry is not None and self._token
        keys = await CozifyCloud(async_get_clientsession(self.hass)).hub_keys(self._token)
        hub_id = entry.data[CONF_HUB_ID]
        if hub_id not in keys:
            return self.async_abort(reason="invalid_auth")
        return self.async_update_reload_and_abort(
            entry, data={**entry.data, CONF_CLOUD_TOKEN: self._token, CONF_HUB_KEY: keys[hub_id]}
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry) -> OptionsFlow:
        return CozifyOptionsFlow()


class CozifyOptionsFlow(OptionsFlow):
    def _appliance_choices(self) -> dict[str, str]:
        """Selectable devices; only known while the entry is loaded (hub data in memory)."""
        coordinator = getattr(self.config_entry, "runtime_data", None)
        choices = eligible_devices(coordinator.devices) if coordinator is not None else {}
        # Keep selected devices visible even if the hub does not report them right now.
        for dev_id in self.config_entry.options.get(CONF_APPLIANCE_DEVICES) or []:
            choices.setdefault(dev_id, dev_id)
        return choices

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Choose what to do: change the settings, or report a problem."""
        return self.async_show_menu(
            step_id="init", menu_options=["settings", *(["report_problem"] if report.PROBLEM_REPORT else [])])

    async def async_step_settings(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        opts = self.config_entry.options
        data = self.config_entry.data
        choices = self._appliance_choices()
        coordinator = getattr(self.config_entry, "runtime_data", None)
        has_covers = bool(opts.get(CONF_INVERT_COVERS)) or (
            coordinator is not None
            and any(coordinator.capabilities(d) & {"LIFT"} for d in coordinator.devices)
        )
        if user_input is not None:
            host = (user_input.get(CONF_HOST) or "").strip() or None
            extra = {CONF_INVERT_COVERS: bool(user_input[CONF_INVERT_COVERS])} if CONF_INVERT_COVERS in user_input else {}
            return self.async_create_entry(
                data={
                    **opts,
                    **extra,
                    CONF_HOST: host,
                    CONF_PREFER_LOCAL: user_input[CONF_PREFER_LOCAL],
                    CONF_READ_ONLY: user_input[CONF_READ_ONLY],
                    CONF_ENTITY_NAMES: user_input[CONF_ENTITY_NAMES],
                    CONF_APPLIANCE_DEVICES: [
                        d for d in user_input.get(CONF_APPLIANCE_DEVICES, opts.get(CONF_APPLIANCE_DEVICES) or [])
                        if d in choices
                    ],
                }
            )
        schema: dict[Any, Any] = {
            vol.Optional(CONF_HOST, default=opts.get(CONF_HOST) or data.get(CONF_HOST) or ""): str,
            vol.Required(CONF_PREFER_LOCAL, default=opts.get(CONF_PREFER_LOCAL, True)): bool,
            vol.Required(
                CONF_READ_ONLY, default=opts.get(CONF_READ_ONLY, data.get(CONF_READ_ONLY, False))
            ): bool,
        }
        schema[vol.Required(CONF_ENTITY_NAMES, default=opts.get(CONF_ENTITY_NAMES, NAMES_ENGLISH))] = SelectSelector(
            SelectSelectorConfig(
                options=[NAMES_ENGLISH, NAMES_LANGUAGE], translation_key=CONF_ENTITY_NAMES,
                mode=SelectSelectorMode.LIST,
            )
        )
        if has_covers:
            schema[vol.Required(CONF_INVERT_COVERS, default=bool(opts.get(CONF_INVERT_COVERS, False)))] = bool
        if choices:
            schema[vol.Optional(CONF_APPLIANCE_DEVICES, default=list(opts.get(CONF_APPLIANCE_DEVICES) or []))] = (
                SelectSelector(
                    SelectSelectorConfig(
                        options=[SelectOptionDict(value=k, label=v) for k, v in choices.items()],
                        multiple=True,
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                )
            )
        return self.async_show_form(step_id="settings", data_schema=vol.Schema(schema))

    # -- report a problem (the shared standard: docs/PROBLEM_REPORT_STANDARD.md) ---------------------
    async def async_step_report_problem(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Page 1: what it is about, when it happened, what happened, and whether to send the names."""
        if not report.PROBLEM_REPORT:
            return self.async_abort(reason="not_available")
        if user_input is not None:
            self._report = await report.async_build(
                self.hass, self.config_entry, user_input["report_area"], user_input["report_when"],
                user_input.get("report_text") or "", bool(user_input.get("report_names", True)))
            return await self.async_step_report_send()

        def pick(key: str, values) -> SelectSelector:
            return SelectSelector(SelectSelectorConfig(
                options=list(values), translation_key=key, mode=SelectSelectorMode.DROPDOWN))

        return self.async_show_form(step_id="report_problem", data_schema=vol.Schema({
            vol.Required("report_area", default="devices"): pick("report_area", report.AREAS),
            vol.Required("report_when", default="day"): pick("report_when", report.WHENS),
            vol.Optional("report_text"): TextSelector(TextSelectorConfig(multiline=True)),
            vol.Optional("report_names", default=True): BooleanSelector(),
        }), description_placeholders={"address": report.SUPPORT_EMAIL})

    async def async_step_report_send(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Page 2: the finished mail and the file. Nothing is sent from here: the user's mail app does it."""
        if user_input is not None:  # nothing changed: closing must neither change the options nor reload
            return self.async_create_entry(title="", data=dict(self.config_entry.options))
        made = self._report
        return self.async_show_form(
            step_id="report_fits" if made["fits"] else "report_file", data_schema=vol.Schema({}),
            description_placeholders={"mailto": made["mailto"], "file": made["file_url"],
                                      "address": report.SUPPORT_EMAIL, "subject": made["subject"]})

    async_step_report_fits = async_step_report_send
    async_step_report_file = async_step_report_send
