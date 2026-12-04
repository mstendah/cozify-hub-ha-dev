"""Hub rooms land in existing Home Assistant areas, also when the area is known by an alias."""
from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr

from custom_components.cozify_hub_dev.const import DOMAIN

from .conftest import HUB_ID, SOCKET


def _socket_device(hass):
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    return next(d for d in devices if (DOMAIN, f"{HUB_ID}_{SOCKET}") in d.identifiers)


async def test_room_matches_area_alias(hass: HomeAssistant, entry, fake_hub):
    areas = ar.async_get(hass)
    office = areas.async_create("Kontoret")
    areas.async_update(office.id, aliases={"office"})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert _socket_device(hass).area_id == office.id
    assert not any(a.name == "Office" for a in areas.async_list_areas())  # no duplicate area


async def test_unknown_room_keeps_its_name(hass: HomeAssistant, setup):
    coordinator = hass.config_entries.async_entries(DOMAIN)[0].runtime_data
    dev = coordinator.devices[SOCKET]
    assert coordinator.suggested_area(dev) == coordinator.room_name(dev)


async def test_same_alias_in_two_homes_prefers_this_hubs_area(hass: HomeAssistant, entry, fake_hub):
    areas = ar.async_get(hass)
    home = areas.async_create("Kontoret")
    areas.async_update(home.id, aliases={"Office"})
    other = areas.async_create("Rosebo, kontoret")
    areas.async_update(other.id, aliases={"Office"})
    # this hub already has a device in "Rosebo, kontoret"
    devreg = dr.async_get(hass)
    hub_dev = devreg.async_get_or_create(config_entry_id=entry.entry_id, identifiers={(DOMAIN, "x")}, name="x")
    devreg.async_update_device(hub_dev.id, area_id=other.id)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert _socket_device(hass).area_id == other.id
