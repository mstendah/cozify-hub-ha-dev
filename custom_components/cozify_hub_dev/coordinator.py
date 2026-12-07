"""Polling coordinator that keeps a local mirror of the hub model."""

from __future__ import annotations

import logging
import time
from collections.abc import Awaitable
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    ApiError,
    AuthError,
    CannotConnect,
    CozifyCloud,
    CozifyError,
    HubClient,
    ReadOnlyError,
    RemoteUnavailable,
    token_expiry,
)
from .appliance import ApplianceTracker
from .const import (
    CONF_APPLIANCE_DEVICES,
    CONF_CLOUD_TOKEN,
    CONF_HUB_KEY,
    DOMAIN,
    EVENT_HUB,
    POLL_INTERVAL_LOCAL,
    POLL_INTERVAL_REMOTE,
    SIGNAL_NEW_DEVICES,
    TOKEN_REFRESH_MARGIN_S,
)

_LOGGER = logging.getLogger(__name__)

# A rejected HubKey is first replaced with a fresh one from the cloud (at most this often)
# before Home Assistant asks the user to sign in again.
HUB_KEY_RETRY_S = 300
# Consecutive rejected polls before Home Assistant asks the user to sign in again.
AUTH_FAILURES_BEFORE_REAUTH = 3

# Delta type -> attribute on the coordinator
DELTA_COLLECTIONS = {
    "DEVICE_DELTA": ("devices", "devices"),
    "GROUP_DELTA": ("groups", "groups"),
    "SCENE_DELTA": ("scenes", "scenes"),
    "RULE_DELTA": ("rules", "rules"),
    "ROOM_DELTA": ("rooms", "rooms"),
    "USER_DELTA": ("users", "users"),
    "ALARM_DELTA": ("alarms", "alarms"),
}

META_REFRESH_S = 300


class CozifyCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Mirror of the hub: devices, rooms, scenes, rules, groups."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: HubClient) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"Cozify Hub {client.hub_id}",
            update_interval=timedelta(seconds=POLL_INTERVAL_REMOTE),
        )
        self.client = client
        self.devices: dict[str, dict[str, Any]] = {}
        self.groups: dict[str, dict[str, Any]] = {}
        self.scenes: dict[str, dict[str, Any]] = {}
        self.rules: dict[str, dict[str, Any]] = {}
        self.rooms: dict[str, dict[str, Any]] = {}
        self.users: dict[str, dict[str, Any]] = {}
        self.alarms: dict[str, dict[str, Any]] = {}
        self._ts = 0
        self._known_devices: set[str] = set()
        self._last_alert: dict[str, int] = {}
        self._meta_checked = 0.0
        self.loaded_platforms: list = []
        self.hub_meta: dict[str, Any] = {}
        # Wall-clock time of the last successful poll (None before the first), for the problem report.
        self.last_poll_ok: float | None = None
        # Device registry id of the hub device (set at setup; parent of all child devices).
        self.hub_device_id: str | None = None
        self.appliances = ApplianceTracker(
            hass, client.hub_id, list(entry.options.get(CONF_APPLIANCE_DEVICES) or [])
        )
        self._hub_key_fetched: float | None = None
        self._auth_failures = 0
        # Last scene/rule on-states announced on the bus (None until the first full poll).
        self._scene_seen: dict[str, bool] | None = None
        self._rule_seen: dict[str, bool] | None = None

    # -- polling -----------------------------------------------------------
    async def _async_update_data(self) -> dict[str, Any]:
        await self._maybe_refresh_token()
        await self._maybe_renew_hub_key()
        try:
            try:
                delta = await self._poll_once()
            except AuthError as err:
                # A single rejection is often a HubKey the cloud has replaced (or a hiccup):
                # fetch the current key with the cloud token and try once more.
                if not await self._refresh_hub_key(f"hub rejected the HubKey: {err}"):
                    raise
                delta = await self._poll_once()
        except AuthError as err:
            self._auth_failures += 1
            if self._auth_failures < AUTH_FAILURES_BEFORE_REAUTH:
                raise UpdateFailed(
                    f"Hub rejected the credentials ({self._auth_failures}/{AUTH_FAILURES_BEFORE_REAUTH}): {err}"
                ) from err
            raise ConfigEntryAuthFailed(str(err)) from err
        except RemoteUnavailable as err:
            raise UpdateFailed(f"Remote access is not enabled for this hub: {err}") from err
        except (CannotConnect, ApiError) as err:
            raise UpdateFailed(str(err)) from err
        except CozifyError as err:
            raise UpdateFailed(str(err)) from err

        self._auth_failures = 0
        self.last_poll_ok = time.time()
        self._apply_delta(delta)
        self.update_interval = timedelta(
            seconds=POLL_INTERVAL_LOCAL if self.client.is_local else POLL_INTERVAL_REMOTE
        )
        return {"timestamp": self._ts}

    def _apply_delta(self, delta: dict[str, Any]) -> None:
        full = bool(delta.get("full"))
        ts = delta.get("timestamp")
        if isinstance(ts, int):
            self._ts = ts
        previous_states = {k: dict(v.get("state") or {}) for k, v in self.devices.items()}
        for item in delta.get("polls", []):
            mapping = DELTA_COLLECTIONS.get(item.get("type"))
            if mapping is None:
                _LOGGER.debug("Ignoring unknown delta type %s", item.get("type"))
                continue
            payload_key, attr = mapping
            store: dict[str, dict[str, Any]] = getattr(self, attr)
            if full:
                store.clear()  # a full delta replaces the categories it contains
            for obj_id, obj in (item.get(payload_key) or {}).items():
                if obj is None:
                    store.pop(obj_id, None)
                    continue
                if attr == "devices" and obj_id in store:
                    merged = {**store[obj_id], **obj}
                    if isinstance(obj.get("state"), dict):
                        merged["state"] = {**store[obj_id].get("state", {}), **obj["state"]}
                    store[obj_id] = merged
                else:
                    store[obj_id] = obj
        self._detect_events(previous_states)
        self._detect_hub_activity()
        self.appliances.update(self.devices, self.room_name)
        self._announce_new_devices()

    def _detect_events(self, previous: dict[str, dict[str, Any]]) -> None:
        """Fire HA bus events for alert style devices (doorbells, smoke ...)."""
        for dev_id, dev in self.devices.items():
            caps = (dev.get("capabilities") or {}).get("values", [])
            if "GENERATE_ALERT" not in caps:
                continue
            state = dev.get("state") or {}
            marker = max(
                int(state.get("alertAt") or 0),
                int(state.get("alertStartAt") or 0),
                int(state.get("lastSeen") or 0) if state.get("alert") else 0,
            )
            last = self._last_alert.get(dev_id)
            self._last_alert[dev_id] = marker
            if last is None:
                continue  # first sight: don't fire for stale alerts
            if state.get("alert") and marker > last:
                self.hass.bus.async_fire(
                    EVENT_HUB,
                    {
                        "hub_id": self.client.hub_id,
                        "device_id": dev_id,
                        "name": dev.get("name"),
                        "type": "alert",
                        "timestamp": marker,
                    },
                )
                async_dispatcher_send(
                    self.hass, f"{DOMAIN}_alert_{self.client.hub_id}_{dev_id}", marker
                )

    def _detect_hub_activity(self) -> None:
        """Announce scenes switching on/off and rules being enabled/disabled in the hub.

        Compared with what was last announced (not with the previous poll), so a change
        made from Home Assistant itself is announced too once the hub confirms it.
        """
        scenes = {sid: bool(sc.get("isOn")) for sid, sc in self.scenes.items()}
        rules = {rid: bool(r.get("is_on")) for rid, r in self.rules.items()}
        if self._scene_seen is not None:
            for sid, on in scenes.items():
                if sid in self._scene_seen and self._scene_seen[sid] != on:
                    sc = self.scenes[sid]
                    self._fire_hub_event(
                        "scene_activated" if on else "scene_deactivated", sid, sc.get("name"), scene_id=sid
                    )
        if self._rule_seen is not None:
            for rid, on in rules.items():
                if rid in self._rule_seen and self._rule_seen[rid] != on:
                    cfg = self.rules[rid].get("config") or {}
                    self._fire_hub_event(
                        "rule_enabled" if on else "rule_disabled", rid, cfg.get("name"),
                        rule_id=rid, rule_type=cfg.get("configType"),
                    )
        self._scene_seen = scenes
        self._rule_seen = rules

    def _fire_hub_event(self, kind: str, object_id: str, name: str | None, **extra: Any) -> None:
        self.hass.bus.async_fire(
            EVENT_HUB,
            {"hub_id": self.client.hub_id, "type": kind, "object_id": object_id,
             "name": name or object_id, **extra},
        )

    def _announce_new_devices(self) -> None:
        new = set(self.devices) - self._known_devices
        if new and self._known_devices:
            async_dispatcher_send(self.hass, SIGNAL_NEW_DEVICES.format(self.client.hub_id), new)
        self._known_devices |= new

    async def _poll_once(self) -> dict[str, Any]:
        if self.client.version is None or time.monotonic() - self._meta_checked > META_REFRESH_S:
            self.hub_meta = await self.client.bootstrap()
            self._meta_checked = time.monotonic()
        return await self.client.poll(self._ts)

    # -- token upkeep ------------------------------------------------------
    async def _refresh_hub_key(self, reason: str, *, force: bool = False) -> bool:
        """Fetch the hub's current HubKey with the cloud token. True if a key was obtained."""
        token = self.client.cloud_token
        if not token:
            return False
        if (
            not force
            and self._hub_key_fetched is not None
            and time.monotonic() - self._hub_key_fetched < HUB_KEY_RETRY_S
        ):
            return False
        self._hub_key_fetched = time.monotonic()
        try:
            keys = await CozifyCloud(self.client._session).hub_keys(token)  # noqa: SLF001
        except CozifyError as err:
            _LOGGER.debug("Could not fetch HubKeys (%s): %s", reason, err)
            return False
        key = keys.get(self.client.hub_id) if isinstance(keys, dict) else None
        if not key:
            return False
        if key != self.client.hub_key:
            _LOGGER.info("Using a renewed HubKey for %s (%s)", self.client.name or self.client.hub_id, reason)
            self.client.hub_key = key
            self.hass.config_entries.async_update_entry(
                self.config_entry, data={**self.config_entry.data, CONF_HUB_KEY: key}
            )
        return True

    async def _maybe_refresh_token(self) -> None:
        token = self.client.cloud_token
        if not token:
            return
        exp = token_expiry(token)
        if exp is None or exp - time.time() > TOKEN_REFRESH_MARGIN_S:
            return
        cloud = CozifyCloud(self.client._session, self.client.cloud_base)  # noqa: SLF001
        try:
            new = await cloud.refresh(token)
        except AuthError:
            _LOGGER.warning("Cozify cloud token expired; re-authentication needed")
            if not self.client.is_local:
                raise ConfigEntryAuthFailed("cloud token expired") from None
            return
        except CozifyError as err:
            _LOGGER.debug("Token refresh failed: %s", err)
            return
        self.client.cloud_token = new
        self.hass.config_entries.async_update_entry(
            self.config_entry, data={**self.config_entry.data, CONF_CLOUD_TOKEN: new}
        )
        # The old session was logged out; make sure the HubKey is the current one.
        await self._refresh_hub_key("cloud token renewed", force=True)

    async def _maybe_renew_hub_key(self) -> None:
        """HubKeys expire like the cloud token (about four weeks); renew one before it does.

        A HubKey is issued for the cloud session it was fetched with, so a key fetched
        before the session was renewed expires earlier than the session itself.
        """
        exp = token_expiry(self.client.hub_key or "")
        if exp is None or exp - time.time() > TOKEN_REFRESH_MARGIN_S:
            return
        await self._refresh_hub_key("HubKey expires soon")

    # -- helpers -----------------------------------------------------------
    def room_name(self, device: dict[str, Any]) -> str | None:
        rooms = device.get("room") or []
        if rooms and rooms[0] in self.rooms:
            return self.rooms[rooms[0]].get("name")
        return None

    def suggested_area(self, device: dict[str, Any]) -> str | None:
        """The Home Assistant area a new device should go to.

        The hub room name is matched against existing areas by name *and alias*, so a
        hub room "Sauna" lands in an existing area "Bastun" that has the alias "Sauna"
        instead of Home Assistant creating a second area. When several areas match
        (two homes both with a "Living Room"), the one that already holds devices of
        this hub wins. Unknown rooms keep their name.
        """
        room = self.room_name(device)
        if not room:
            return None
        wanted = _norm(room)
        matches = [
            area
            for area in ar.async_get(self.hass).async_list_areas()
            if wanted == _norm(area.name) or any(wanted == _norm(a) for a in area.aliases or ())
        ]
        if not matches:
            return room
        if len(matches) > 1:
            entry_id = self.config_entry.entry_id
            used = {
                d.area_id
                for d in dr.async_entries_for_config_entry(dr.async_get(self.hass), entry_id)
                if d.area_id
            }
            own = [area for area in matches if area.id in used]
            if own:
                return own[0].name
        return matches[0].name

    def capabilities(self, device_id: str) -> set[str]:
        dev = self.devices.get(device_id, {})
        return set((dev.get("capabilities") or {}).get("values", []))

    async def hub_call(self, call: Awaitable[Any]) -> Any:
        """Await a request to the hub; a failure reaches the user as a translated error."""
        try:
            return await call
        except ReadOnlyError as err:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="read_only_blocked") from err
        except CozifyError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="hub_error",
                translation_placeholders={"error": str(err)}) from err

    async def async_send(self, commands: list[dict[str, Any]], optimistic: dict[str, dict] | None = None) -> None:
        """Send device commands and optionally patch local state at once."""
        await self.hub_call(self.client.device_command(commands))
        if optimistic:
            for dev_id, patch in optimistic.items():
                if dev_id in self.devices:
                    state = self.devices[dev_id].setdefault("state", {})
                    state.update(patch)
            self.async_update_listeners()


def _norm(name: str) -> str:
    return " ".join(str(name).casefold().split())
