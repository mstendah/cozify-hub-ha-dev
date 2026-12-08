"""The Cozify Hub integration."""

from __future__ import annotations

import logging
import uuid

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers import translation
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from . import report, spec
from .api import HubClient
from .const import (
    CLOUD_BASES,
    CONF_CLIENT_ID,
    CONF_CLOUD_BASE,
    CONF_CLOUD_TOKEN,
    CONF_HOST,
    CONF_HUB_ID,
    CONF_HUB_KEY,
    CONF_PREFER_LOCAL,
    CONF_READ_ONLY,
    DOMAIN,
)
from .coordinator import CozifyCoordinator
from .dashboard import async_setup_dashboard
from .services import async_register_services

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.CLIMATE,
    Platform.COVER,
    Platform.EVENT,
    Platform.FAN,
    Platform.LIGHT,
    Platform.NUMBER,
    Platform.SCENE,
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.VALVE,
]
# Read-only hubs get no controllable entities at all: states are mirrored as
# sensors / binary sensors, so nothing in the UI can write to the hub.
# (The switch platform is loaded too, but only for the read-only toggle itself.)
READ_ONLY_PLATFORMS = [Platform.BINARY_SENSOR, Platform.EVENT, Platform.SENSOR, Platform.SWITCH]


def is_read_only(entry: ConfigEntry) -> bool:
    return bool(entry.options.get(CONF_READ_ONLY, entry.data.get(CONF_READ_ONLY, False)))


def platforms_for(entry: ConfigEntry) -> list[Platform]:
    return READ_ONLY_PLATFORMS if is_read_only(entry) else PLATFORMS

type CozifyConfigEntry = ConfigEntry[CozifyCoordinator]

# Set up from the UI only; async_setup exists just to register the services.
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    async_register_services(hass)
    await async_setup_dashboard(hass)
    report.async_setup_report(hass, report.PROBLEM_REPORT)
    return True


def build_client(hass: HomeAssistant, entry: ConfigEntry) -> HubClient:
    data = entry.data
    return HubClient(
        async_get_clientsession(hass),
        hub_id=data[CONF_HUB_ID],
        hub_key=data[CONF_HUB_KEY],
        cloud_token=data.get(CONF_CLOUD_TOKEN),
        cloud_base=data.get(CONF_CLOUD_BASE, CLOUD_BASES[0]),
        host=entry.options.get(CONF_HOST) or data.get(CONF_HOST),
        prefer_local=entry.options.get(CONF_PREFER_LOCAL, True),
        read_only=is_read_only(entry),
        client_id=data.get(CONF_CLIENT_ID) or f"ha-{uuid.uuid4()}",
    )


async def async_setup_entry(hass: HomeAssistant, entry: CozifyConfigEntry) -> bool:
    # Read the API spec file outside the event loop (it is cached afterwards).
    await hass.async_add_executor_job(spec.load_spec)
    client = build_client(hass, entry)
    coordinator = CozifyCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    # Remember what was loaded: the mode may have changed by the time we unload.
    coordinator.loaded_platforms = platforms_for(entry)

    # Register the hub device so child devices can reference it.
    from homeassistant.helpers import device_registry as dr

    from .entity import hub_device_kwargs

    hub_device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, **hub_device_kwargs(coordinator)
    )
    coordinator.hub_device_id = hub_device.id

    _remove_beta_leftovers(hass, entry, coordinator)
    # English names of device classes (Temperature, Battery ...) so that names and ids can stay English in any language.
    await translation.async_get_translations(hass, "en", "entity_component", {str(p) for p in coordinator.loaded_platforms})
    await hass.config_entries.async_forward_entry_setups(entry, coordinator.loaded_platforms)
    entry.async_on_unload(entry.add_update_listener(_options_updated))
    return True


async def _options_updated(hass: HomeAssistant, entry: CozifyConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


def _remove_beta_leftovers(hass: HomeAssistant, entry: ConfigEntry, coordinator: CozifyCoordinator) -> None:
    """Versions 0.5.8 to 0.6.0 had a beta test programme: take away its repair issue and button entity.

    A stored ``beta_reported`` option from those versions is simply ignored.
    """
    ir.async_delete_issue(hass, DOMAIN, f"beta_test_{entry.entry_id}")
    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id("button", DOMAIN, f"{coordinator.client.hub_id}_beta_report")
    if entity_id is not None:
        registry.async_remove(entity_id)


async def async_unload_entry(hass: HomeAssistant, entry: CozifyConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, entry.runtime_data.loaded_platforms)
