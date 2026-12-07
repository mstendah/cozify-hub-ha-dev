"""Appliance signals: running sensor and the cozify_hub_dev_appliance bus event (Cozify HAN contract)."""
from __future__ import annotations

from datetime import timedelta

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.cozify_hub_dev.appliance import ApplianceTracker, eligible_devices, signal_source
from custom_components.cozify_hub_dev.const import (
    APPLIANCE_SCHEMA_VERSION,
    DOMAIN,
    EVENT_APPLIANCE,
)

from .conftest import CO2, DOORBELL, HUB_ID, LIGHT, SOCKET, THERMO


def _sensor(hass, dev_id):
    reg = er.async_get(hass)
    return reg.async_get_entity_id("binary_sensor", DOMAIN, f"{HUB_ID}_{dev_id}_appliance_running")


class Clock:
    def __init__(self) -> None:
        self.t = 1_000_000.0

    def __call__(self) -> float:
        return self.t


@pytest.fixture
def clock(monkeypatch):
    c = Clock()
    monkeypatch.setattr("custom_components.cozify_hub_dev.appliance._now", c)
    return c


@pytest.fixture
async def app_setup(hass, entry: MockConfigEntry, fake_hub, clock):
    hass.config_entries.async_update_entry(entry, options={"appliance_devices": [SOCKET, THERMO]})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return fake_hub["hub"]


async def _poll(hass, seconds):
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=seconds))
    await hass.async_block_till_done()


def test_signal_sources():
    assert signal_source({"ACTIVE_POWER", "ON_OFF"}, {}) == "power"
    assert signal_source({"CONTROL_TEMPERATURE"}, {"heatingDemand": 0}) == "heating_demand"
    assert signal_source({"CONTROL_TEMPERATURE", "AIRCON"}, {"heatingDemand": 0}) is None
    assert signal_source({"ON_OFF"}, {}) == "switch"
    assert signal_source({"TEMPERATURE"}, {}) is None


async def test_eligible_devices(hass, setup):
    coordinator = hass.config_entries.async_entries(DOMAIN)[0].runtime_data
    choices = eligible_devices(coordinator.devices)
    assert SOCKET in choices and THERMO in choices
    assert LIGHT not in choices  # lights are below what the meter-side learning sees
    assert CO2 not in choices and DOORBELL not in choices
    assert choices[SOCKET] == "Coffee machine plug (measures power)"
    assert choices[THERMO] == "Hall thermostat (heating demand)"


def test_meters_and_unnamed_devices_are_not_offered():
    devs = {
        "han": {"name": "Cozify HAN", "capabilities": {"values": ["ACTIVE_POWER", "PHASE_I", "PHASE_P"]}, "state": {}},
        "anon": {"name": "?", "capabilities": {"values": ["ACTIVE_POWER", "ON_OFF"]}, "state": {}},
        "relay": {"name": "Sauna relay", "capabilities": {"values": ["ON_OFF"]}, "state": {}},
    }
    assert eligible_devices(devs) == {"relay": "Sauna relay (on/off)"}


async def test_no_sensors_unless_selected(hass: HomeAssistant, setup):
    assert _sensor(hass, SOCKET) is None


async def test_measured_appliance_cycle(hass: HomeAssistant, app_setup, clock):
    events = []
    hass.bus.async_listen(EVENT_APPLIANCE, lambda e: events.append(e.data))
    eid = _sensor(hass, SOCKET)
    assert hass.states.get(eid).state == "off"  # fixture plug draws 0 W
    assert not events  # the initial state is not announced

    app_setup.push_device_delta(SOCKET, {"activePower": 1200.0})
    await _poll(hass, 10)
    assert hass.states.get(eid).state == "on"
    on = events[-1]
    assert on["state"] == "on" and on["schema"] == APPLIANCE_SCHEMA_VERSION
    assert on["appliance"] == "Coffee machine plug" and on["source"] == "power"
    assert on["power_w"] == 1200.0 and on["entity_id"] == eid and on["hub_id"] == HUB_ID

    # standby flicker inside the hysteresis band keeps it running
    clock.t += 360  # 6 min at 1200 W = 120 Wh
    app_setup.push_device_delta(SOCKET, {"activePower": 8.0})
    await _poll(hass, 20)
    assert hass.states.get(eid).state == "on"
    clock.t += 36  # 36 s at 8 W = 0.08 Wh
    app_setup.push_device_delta(SOCKET, {"activePower": 1.0})
    await _poll(hass, 30)
    st = hass.states.get(eid)
    assert st.state == "off"
    off = events[-1]
    assert off["state"] == "off" and off["duration_s"] == 396
    assert off["energy_wh"] == 120.1 and off["peak_w"] == 1200.0
    assert off["power_w"] == round(120.08 * 3600 / 396, 1)
    assert st.attributes["last_run_energy_wh"] == off["energy_wh"]
    assert len(events) == 2


async def test_heating_demand_appliance(hass: HomeAssistant, app_setup):
    events = []
    hass.bus.async_listen(EVENT_APPLIANCE, lambda e: events.append(e.data))
    eid = _sensor(hass, THERMO)
    before = hass.states.get(eid).state
    app_setup.push_device_delta(THERMO, {"heatingDemand": 0})
    await _poll(hass, 10)
    app_setup.push_device_delta(THERMO, {"heatingDemand": 60})
    await _poll(hass, 20)
    assert hass.states.get(eid).state == "on"
    assert events[-1]["source"] == "heating_demand" and "energy_wh" not in events[-1]
    assert before in {"on", "off"}


async def test_unreachable_device_does_not_fire(hass: HomeAssistant, app_setup):
    events = []
    hass.bus.async_listen(EVENT_APPLIANCE, lambda e: events.append(e.data))
    app_setup.push_device_delta(SOCKET, {"reachable": False, "activePower": 500.0})
    await _poll(hass, 10)
    assert not events


async def test_options_select_and_deselect(hass: HomeAssistant, entry, fake_hub):
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    r = await hass.config_entries.options.async_init(entry.entry_id)
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"next_step_id": "settings"})
    r = await hass.config_entries.options.async_configure(
        r["flow_id"], {"host": "192.0.2.10", "prefer_local": True, "read_only": True,
                       "appliance_devices": [SOCKET]},
    )
    assert r["type"] == FlowResultType.CREATE_ENTRY
    assert entry.options["appliance_devices"] == [SOCKET]
    await hass.async_block_till_done()
    # works in read-only mode too (it is only a sensor)
    assert _sensor(hass, SOCKET) and hass.states.get(_sensor(hass, SOCKET))

    r = await hass.config_entries.options.async_init(entry.entry_id)
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"next_step_id": "settings"})
    r = await hass.config_entries.options.async_configure(
        r["flow_id"], {"host": "192.0.2.10", "prefer_local": True, "read_only": True, "appliance_devices": []},
    )
    await hass.async_block_till_done()
    assert _sensor(hass, SOCKET) is None  # deselected -> removed from the registry


async def test_tracker_ignores_unselected_and_uses_report_time(hass):
    fired = []
    hass.bus.async_listen(EVENT_APPLIANCE, lambda e: fired.append(e.data))
    t = ApplianceTracker(hass, "hub", ["a"])
    devs = {
        "a": {"name": "Sauna", "capabilities": {"values": ["ON_OFF"]}, "state": {"isOn": False}},
        "b": {"name": "Lamp", "capabilities": {"values": ["ON_OFF"]}, "state": {"isOn": False}},
    }
    t.update(devs, now=1000.0)
    devs["a"]["state"] = {"isOn": True, "lastSeen": 995_000}
    devs["b"]["state"] = {"isOn": True}
    t.update(devs, now=1001.0)
    await hass.async_block_till_done()
    assert [e["appliance"] for e in fired] == ["Sauna"]
    assert fired[0]["timestamp"] == 995.0
    devs["a"]["state"] = {"isOn": False}
    t.update(devs, now=1600.0)
    await hass.async_block_till_done()
    assert fired[-1]["state"] == "off" and fired[-1]["duration_s"] == 605
    assert "energy_wh" not in fired[-1]  # not measured


async def test_run_under_way_at_start_has_no_partial_numbers(hass):
    fired = []
    hass.bus.async_listen(EVENT_APPLIANCE, lambda e: fired.append(e.data))
    t = ApplianceTracker(hass, "hub", ["p"])
    dev = {"p": {"name": "Sauna", "capabilities": {"values": ["ACTIVE_POWER"]}, "state": {"activePower": 6000}}}
    t.update(dev, now=0.0)
    dev["p"]["state"] = {"activePower": 0}
    t.update(dev, now=600.0)
    await hass.async_block_till_done()
    assert fired[-1]["state"] == "off"
    assert not {"duration_s", "energy_wh", "power_w", "peak_w"} & set(fired[-1])
