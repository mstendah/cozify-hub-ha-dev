"""Hub scene/rule activity: bus events and device triggers in the automation editor."""
from __future__ import annotations

from datetime import timedelta

from homeassistant.components import automation
from homeassistant.components.device_automation import DeviceAutomationType
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    async_fire_time_changed,
    async_get_device_automations,
)

from custom_components.cozify_hub_dev.const import DOMAIN, EVENT_HUB

from .conftest import HUB_ID, RULE, SCENE


async def _poll(hass, seconds):
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=seconds))
    await hass.async_block_till_done()


def _hub_device(hass):
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    return next(d for d in devices if (DOMAIN, HUB_ID) in d.identifiers)


async def test_scene_and_rule_events(hass: HomeAssistant, setup):
    events = []
    hass.bus.async_listen(EVENT_HUB, lambda e: events.append(e.data))
    await _poll(hass, 10)
    assert not events  # nothing changed, nothing announced
    setup.push_delta("SCENE_DELTA", "scenes", SCENE, {**setup.scenes_data[SCENE], "isOn": True})
    setup.push_delta("RULE_DELTA", "rules", RULE, {**setup.rules_data[RULE], "is_on": False})
    await _poll(hass, 20)
    kinds = {(e["type"], e["object_id"]) for e in events}
    assert ("scene_activated", SCENE) in kinds and ("rule_disabled", RULE) in kinds
    scene_ev = next(e for e in events if e["type"] == "scene_activated")
    assert scene_ev["name"] == "Evening" and scene_ev["hub_id"] == HUB_ID


async def test_rule_switched_from_ha_is_announced(hass: HomeAssistant, setup):
    events = []
    hass.bus.async_listen(EVENT_HUB, lambda e: events.append(e.data))
    from homeassistant.helpers import entity_registry as er

    eid = er.async_get(hass).async_get_entity_id("switch", DOMAIN, f"{HUB_ID}_rule_{RULE}")
    await hass.services.async_call("switch", "turn_off", {"entity_id": eid}, blocking=True)
    setup.push_delta("RULE_DELTA", "rules", RULE, {**setup.rules_data[RULE]})
    await _poll(hass, 10)
    assert [e["type"] for e in events] == ["rule_disabled"]


async def test_device_triggers_listed(hass: HomeAssistant, setup):
    device = _hub_device(hass)
    triggers = await async_get_device_automations(hass, DeviceAutomationType.TRIGGER, device.id)
    ours = [t for t in triggers if t["domain"] == DOMAIN]
    types = {(t["type"], t["subtype"], t["object_id"]) for t in ours}
    assert ("scene_activated", "Evening", SCENE) in types
    assert ("rule_disabled", "Coffee watcher", RULE) in types
    assert len(ours) == 4


async def test_device_trigger_fires_automation(hass: HomeAssistant, setup):
    device = _hub_device(hass)
    calls = []
    hass.services.async_register("test", "automation", lambda call: calls.append(call.data))
    assert await async_setup_component(
        hass, automation.DOMAIN,
        {automation.DOMAIN: [{
            "trigger": {"platform": "device", "domain": DOMAIN, "device_id": device.id,
                        "type": "scene_activated", "subtype": "Old name", "object_id": SCENE},
            "action": {"service": "test.automation", "data": {"name": "{{ trigger.event.data.name }}"}},
        }]},
    )
    await hass.async_block_till_done()
    setup.push_delta("SCENE_DELTA", "scenes", SCENE, {**setup.scenes_data[SCENE], "isOn": True})
    await _poll(hass, 10)
    assert calls == [{"name": "Evening"}]  # matched by id, so a renamed scene still triggers
