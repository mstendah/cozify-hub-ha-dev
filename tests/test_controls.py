"""Curtains, valves, ventilation, air conditioners and writable values."""
from __future__ import annotations

import copy

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from custom_components.cozify_hub_dev.const import DOMAIN

from .conftest import HUB_ID

CURTAIN = "50000000-0000-4000-8000-000000000001"
SOMFY = "50000000-0000-4000-8000-000000000002"
VALVE = "50000000-0000-4000-8000-000000000003"
VU = "50000000-0000-4000-8000-000000000004"
FAN = "50000000-0000-4000-8000-000000000005"
AIRCON = "50000000-0000-4000-8000-000000000006"
SPEAKER = "50000000-0000-4000-8000-000000000007"
SETPOINT = "50000000-0000-4000-8000-000000000008"


def _dev(dev_id, name, caps, state, **extra):
    return {
        "id": dev_id, "name": name, "rwx": 509, "manufacturer": "Test", "model": name, "room": [], "zones": [],
        "state": {"reachable": True, "lastSeen": 1793914039897, **state},
        "capabilities": {"type": "SET", "values": ["DEVICE", *caps]}, "groups": [], "timestamp": 1, **extra,
    }


EXTRA = {
    CURTAIN: _dev(CURTAIN, "Curtain", ["LIFT", "TILT", "SHUTTER", "ON_OFF"],
                  {"type": "STATE_SHUTTER", "liftPct": 30, "tiltPct": 10, "motorStatus": 0, "isOn": True}),
    SOMFY: _dev(SOMFY, "Somfy blind", ["SHUTTER", "ON_OFF"], {"type": "STATE_SHUTTER", "isOn": False}),
    VALVE: _dev(VALVE, "Floor valve", ["VALVE"], {"type": "STATE_VALVE", "openPct": 0.25}),
    VU: _dev(VU, "Ventilation", ["VU", "FAN_MODE", "VU_FN_FIREPLACE", "TEMPERATURE"],
             {"type": "STATE_VENTILATION", "mode": 3, "fanMode": 2, "fn_fireplace": False, "temperature": 19.5}),
    FAN: _dev(FAN, "Fan", ["FAN_MODE"], {"type": "STATE_VENTILATION", "fanMode": 6}),
    AIRCON: _dev(AIRCON, "Heat pump", ["AIRCON", "TEMPERATURE", "ON_OFF", "CONTROL_TEMPERATURE"],
                 {"type": "STATE_AIRCON", "isOn": True, "mode": "heat", "fan": "auto", "targetTemp": 21,
                  "hswing": False, "temperature": 20.1},
                 mode_capabilities=[
                     {"type": "AIRPATROL_CAPABILITY", "modes": ["heat", "lowheat"], "fan": ["auto", "min", "max"],
                      "tempMin": 10, "tempMax": 30, "hswing": True},
                     {"type": "AIRPATROL_CAPABILITY", "modes": ["cool", "dry"], "fan": ["auto", "max"],
                      "tempMin": 18, "tempMax": 28, "hswing": False},
                 ]),
    SPEAKER: _dev(SPEAKER, "Siren", ["PLAY_VOLUME", "PLAY_MUTE", "SIGNAL"],
                  {"type": "STATE_SPEAKER", "playVolume": 40, "playMute": False, "isOn": False}),
    SETPOINT: _dev(SETPOINT, "Room setpoint", ["SETPOINT_TEMPERATURE", "TEMPERATURE"],
                   {"type": "STATE_SETPOINT_TEMPERATURE", "setpointTemp": 21.5, "temperature": 20.0}),
}


@pytest.fixture
def with_controls(fake_hub, monkeypatch):
    from . import conftest

    orig = conftest.FakeHub.__init__

    def init(self, *a, **kw):
        orig(self, *a, **kw)
        self.devices_data.update(copy.deepcopy(EXTRA))

    monkeypatch.setattr(conftest.FakeHub, "__init__", init)
    return fake_hub


@pytest.fixture
async def ctl(hass, entry, with_controls):
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return with_controls["hub"]


@pytest.fixture
async def ro_ctl(hass, ro_entry, with_controls):
    assert await hass.config_entries.async_setup(ro_entry.entry_id)
    await hass.async_block_till_done()
    return with_controls["hub"]


def eid(hass, platform, dev_id, key):
    return er.async_get(hass).async_get_entity_id(platform, DOMAIN, f"{HUB_ID}_{dev_id}_{key}")


def last_state(hub):
    return hub.commands()[-1][0]


async def call(hass, domain, service, entity_id, **data):
    await hass.services.async_call(domain, service, {"entity_id": entity_id, **data}, blocking=True)


# -- curtains -------------------------------------------------------------------------
async def test_curtain(hass: HomeAssistant, ctl):
    cover = eid(hass, "cover", CURTAIN, "cover")
    st = hass.states.get(cover)
    assert st.state == "open"
    assert st.attributes["current_position"] == 30
    assert st.attributes["current_tilt_position"] == 10
    assert eid(hass, "switch", CURTAIN, "switch") is None  # no plain on/off switch any more

    await call(hass, "cover", "set_cover_position", cover, position=70)
    assert last_state(ctl) == {"type": "CMD_DEVICE", "id": CURTAIN, "state": {"type": "STATE_SHUTTER", "liftPct": 70}}
    await call(hass, "cover", "close_cover", cover)
    assert last_state(ctl)["state"]["liftPct"] == 0
    assert hass.states.get(cover).state == "closed"
    await call(hass, "cover", "set_cover_tilt_position", cover, tilt_position=55)
    assert last_state(ctl)["state"] == {"type": "STATE_SHUTTER", "tiltPct": 55}


async def test_curtain_motor_direction(hass: HomeAssistant, ctl):
    cover = eid(hass, "cover", CURTAIN, "cover")
    ctl.push_device_delta(CURTAIN, {**EXTRA[CURTAIN]["state"], "motorStatus": -1})
    await hass.config_entries.async_entries(DOMAIN)[0].runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(cover).state == "closing"


async def test_curtain_inverted(hass: HomeAssistant, entry, with_controls):
    hass.config_entries.async_update_entry(entry, options={"invert_covers": True})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    hub = with_controls["hub"]
    cover = eid(hass, "cover", CURTAIN, "cover")
    assert hass.states.get(cover).attributes["current_position"] == 70
    await call(hass, "cover", "open_cover", cover)
    assert last_state(hub)["state"]["liftPct"] == 0


async def test_positionless_shutter(hass: HomeAssistant, ctl):
    cover = eid(hass, "cover", SOMFY, "cover")
    st = hass.states.get(cover)
    assert st.state == "closed"
    assert "current_position" not in st.attributes
    await call(hass, "cover", "open_cover", cover)
    assert last_state(ctl) == {"type": "CMD_DEVICE_ON", "id": SOMFY}
    assert hass.states.get(cover).state == "open"


# -- valves -----------------------------------------------------------------------------
async def test_valve(hass: HomeAssistant, ctl):
    valve = eid(hass, "valve", VALVE, "valve")
    assert hass.states.get(valve).attributes["current_position"] == 25
    await call(hass, "valve", "set_valve_position", valve, position=80)
    assert last_state(ctl)["state"] == {"type": "STATE_VALVE", "openPct": 0.8}
    await call(hass, "valve", "close_valve", valve)
    assert last_state(ctl)["state"]["openPct"] == 0
    assert hass.states.get(valve).state == "closed"


def test_valve_percent_scale():
    from custom_components.cozify_hub_dev.valve import valve_position

    assert valve_position({"openPct": 0.5}) == 50
    assert valve_position({"openPct": 45}) == 45
    assert valve_position({"openPct": 1}) == 100
    assert valve_position({"openPct": 1}, percent_scale=True) == 1
    assert valve_position({}) is None


# -- ventilation and fans --------------------------------------------------------------------
async def test_ventilation_unit(hass: HomeAssistant, ctl):
    fan = eid(hass, "fan", VU, "fan")
    st = hass.states.get(fan)
    assert st.state == "on"
    assert st.attributes["preset_mode"] == "home"
    assert st.attributes["percentage"] == 40  # fanMode 2 = low
    assert set(st.attributes["preset_modes"]) == {"traveling", "away", "home", "boost", "auto"}

    await call(hass, "fan", "set_preset_mode", fan, preset_mode="boost")
    assert last_state(ctl)["state"] == {"type": "STATE_VENTILATION", "mode": 4}
    await call(hass, "fan", "set_percentage", fan, percentage=100)
    assert last_state(ctl)["state"] == {"type": "STATE_VENTILATION", "fanMode": 5}
    await call(hass, "fan", "turn_off", fan)
    assert last_state(ctl)["state"] == {"type": "STATE_VENTILATION", "mode": 0}
    assert hass.states.get(fan).state == "off"

    fire = eid(hass, "switch", VU, "set_fn_fireplace")
    await call(hass, "switch", "turn_on", fire)
    assert last_state(ctl)["state"] == {"type": "STATE_VENTILATION", "fn_fireplace": True}
    # measurements of the unit stay sensors
    assert eid(hass, "sensor", VU, "temperature") is not None


async def test_fan_speeds(hass: HomeAssistant, ctl):
    fan = eid(hass, "fan", FAN, "fan")
    st = hass.states.get(fan)
    assert st.state == "on"
    assert st.attributes["preset_mode"] == "auto"
    assert st.attributes["percentage"] is None
    await call(hass, "fan", "set_percentage", fan, percentage=20)
    assert last_state(ctl)["state"] == {"type": "STATE_VENTILATION", "fanMode": 1}
    await call(hass, "fan", "turn_off", fan)
    assert last_state(ctl)["state"] == {"type": "STATE_VENTILATION", "fanMode": 0}


# -- air conditioner ---------------------------------------------------------------------
async def test_aircon(hass: HomeAssistant, ctl):
    clim = eid(hass, "climate", AIRCON, "climate")
    st = hass.states.get(clim)
    assert st.state == "heat"
    assert set(st.attributes["hvac_modes"]) == {"off", "heat", "cool", "dry"}
    assert st.attributes["fan_modes"] == ["auto", "min", "max"]
    assert st.attributes["min_temp"] == 10
    assert st.attributes["temperature"] == 21
    assert st.attributes["preset_modes"] == ["none", "low_heat"]
    assert st.attributes["swing_modes"] == ["off", "horizontal"]

    await call(hass, "climate", "set_temperature", clim, temperature=23)
    assert last_state(ctl)["state"] == {"type": "STATE_AIRCON", "isOn": True, "mode": "heat", "fan": "auto",
                                        "targetTemp": 23.0, "hswing": False}
    await call(hass, "climate", "set_hvac_mode", clim, hvac_mode="cool")
    assert last_state(ctl)["state"]["mode"] == "cool"
    assert hass.states.get(clim).attributes["fan_modes"] == ["auto", "max"]  # cool profile
    await call(hass, "climate", "set_hvac_mode", clim, hvac_mode="off")
    assert last_state(ctl)["state"]["isOn"] is False
    assert hass.states.get(clim).state == "off"


# -- writable values -----------------------------------------------------------------------
async def test_numbers_and_switches(hass: HomeAssistant, ctl):
    vol = eid(hass, "number", SPEAKER, "set_playVolume")
    assert hass.states.get(vol).state == "40.0"
    await call(hass, "number", "set_value", vol, value=75)
    assert last_state(ctl)["state"] == {"type": "STATE_SPEAKER", "playVolume": 75}
    mute = eid(hass, "switch", SPEAKER, "set_playMute")
    await call(hass, "switch", "turn_on", mute)
    assert last_state(ctl)["state"] == {"type": "STATE_SPEAKER", "playMute": True}
    assert eid(hass, "switch", SPEAKER, "set_isOn") is not None  # SIGNAL without ON_OFF

    sp = eid(hass, "number", SETPOINT, "set_setpointTemp")
    await call(hass, "number", "set_value", sp, value=22.5)
    assert last_state(ctl)["state"] == {"type": "STATE_SETPOINT_TEMPERATURE", "setpointTemp": 22.5}


# -- read-only mirrors -------------------------------------------------------------------------
async def test_read_only_mirrors(hass: HomeAssistant, ro_ctl):
    for platform in ("cover", "valve", "fan", "number"):
        assert hass.states.async_entity_ids(platform) == []
    assert ro_ctl.commands() == []

    def val(platform, dev_id, key):
        return hass.states.get(eid(hass, platform, dev_id, key)).state

    assert val("sensor", CURTAIN, "cover_position") == "30"
    assert val("sensor", VALVE, "valve_opening") == "25"
    assert val("sensor", VU, "ventilation_mode") == "home"
    assert val("sensor", VU, "fan_speed") == "low"
    assert val("sensor", AIRCON, "aircon_mode") == "heat"
    assert val("sensor", SPEAKER, "value_playVolume") == "40"
    assert val("binary_sensor", SPEAKER, "state_playMute") == "off"
    assert val("binary_sensor", VU, "state_fn_fireplace") == "off"


# -- diagnostics ----------------------------------------------------------------------
async def test_diagnostics_beta_section_is_anonymous(hass: HomeAssistant, entry, with_controls, monkeypatch):
    import json

    from custom_components.cozify_hub_dev.diagnostics import async_get_config_entry_diagnostics

    # Real devices have models distinct from their names; also put a room name into a state value.
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    c = entry.runtime_data
    for n, dev_id in enumerate(list(c.devices)):
        c.devices[dev_id] = {**copy.deepcopy(c.devices[dev_id]), "model": f"Model {n}"}
    c.devices[CURTAIN]["state"]["note"] = "Moved by Office"
    c.devices[CURTAIN]["room"] = [next(iter(c.rooms))]

    diag = await async_get_config_entry_diagnostics(hass, entry)
    beta = {b["id"]: b for b in diag["beta_devices"]}
    assert len(beta) == len(EXTRA)
    curtain = next(b for b in diag["beta_devices"] if b["state"].get("liftPct") == 30)
    assert curtain["label"].startswith("Device ")
    assert curtain["capabilities"] == sorted(curtain["capabilities"])
    assert {"LIFT", "TILT", "SHUTTER"} <= set(curtain["capabilities"])
    assert curtain["state"]["type"] == "STATE_SHUTTER"
    assert curtain["state"]["note"] == "Moved by [name]"
    assert curtain["room"].startswith("Room ")
    assert curtain["manufacturer"] == "Test"
    aircon = next(b for b in diag["beta_devices"] if "AIRCON" in b["capabilities"])
    assert aircon["mode_capabilities"] == EXTRA[AIRCON]["mode_capabilities"]
    assert "mode_capabilities" not in curtain
    # Ids are placeholders, and stable between downloads.
    assert all(k.startswith("dev-") for k in diag["devices"])
    assert diag == await async_get_config_entry_diagnostics(hass, entry)

    dump = json.dumps(diag)
    names = [d["name"] for d in c.devices.values()] + [r["name"] for r in c.rooms.values()]
    names += [s["name"] for s in c.scenes.values()] + [r["config"]["name"] for r in c.rules.values()]
    names += ["Test Hub"]
    for name in names:
        assert name not in dump, name
    for dev_id in list(c.devices) + list(c.rooms) + list(c.scenes) + list(c.rules) + [HUB_ID]:
        assert dev_id not in dump, dev_id
