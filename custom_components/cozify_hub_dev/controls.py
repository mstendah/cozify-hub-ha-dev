"""Shared helpers for controllable device families documented in the Hub API.

Every family here is driven by the API documentation (docs revision 0.8):

* curtains and blinds   STATE_SHUTTER      LIFT liftPct, TILT tiltPct, SHUTTER motorStatus
* valves                STATE_VALVE        VALVE openPct (0.0 to 1.0)
* ventilation and fans  STATE_VENTILATION  VU mode, FAN_MODE fanMode, VU_FN_FIREPLACE fn_fireplace
* air conditioners      STATE_AIRCON       AIRCON mode / fan / targetTemp / hswing, isOn
* writable values       (number / switch)  setpoints, read/write values, speaker volume and mute

Commands are CMD_DEVICE with a partial state object carrying the state type, the same
way thermostats and lights are commanded.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.const import PERCENTAGE, UnitOfTemperature

# Device families handled by dedicated platforms (no plain on/off switch for them).
COVER_CAPS = {"LIFT", "TILT", "SHUTTER"}
VALVE_CAPS = {"VALVE"}
FAN_CAPS = {"VU", "FAN_MODE"}
AIRCON_CAPS = {"AIRCON"}
DEDICATED_CAPS = COVER_CAPS | VALVE_CAPS | FAN_CAPS | AIRCON_CAPS

STATE_TYPE_FOR = {
    "LIFT": "STATE_SHUTTER", "TILT": "STATE_SHUTTER", "SHUTTER": "STATE_SHUTTER",
    "VALVE": "STATE_VALVE", "VU": "STATE_VENTILATION", "FAN_MODE": "STATE_VENTILATION",
    "VU_FN_FIREPLACE": "STATE_VENTILATION", "AIRCON": "STATE_AIRCON",
    "SETPOINT_TEMPERATURE": "STATE_SETPOINT_TEMPERATURE", "RW_VALUE": "STATE_RW_VALUE",
    "PLAY_VOLUME": "STATE_SPEAKER", "REC_VOLUME": "STATE_SPEAKER", "PLAY_MUTE": "STATE_SPEAKER",
    "REC_MUTE": "STATE_SPEAKER", "SIGNAL": "STATE_SIGNAL", "SETPOINT": "STATE_SETPOINT_TEMPERATURE",
}

# Ventilation unit operating modes (VU, STATE_VENTILATION.mode).
VU_MODES = {0: "stopped", 1: "traveling", 2: "away", 3: "home", 4: "boost"}
# Fan speeds (FAN_MODE, STATE_VENTILATION.fanMode): 0 off, 1..5 speeds, 6 auto.
FAN_SPEEDS = ["min", "low", "medium", "high", "max"]
FAN_OFF, FAN_AUTO = 0, 6
# Air conditioner modes (AIRCON state.mode).
AIRCON_MODES = ["auto", "cool", "dry", "heat", "lowheat"]
AIRCON_FANS = ["auto", "min", "norm", "max"]


@dataclass(frozen=True)
class ControlDef:
    """A writable state attribute exposed as a number or a switch."""

    cap: str
    key: str
    platform: str  # "number" or "switch"
    translation_key: str  # entity.<platform>.<key>.name in strings.json (also for the read-only mirrors)
    unit: str | None = None
    minimum: float = 0
    maximum: float = 100
    step: float = 1
    temperature: bool = False
    box: bool = False
    needs_missing: str | None = None  # only when this capability is absent


CONTROL_DEFS: tuple[ControlDef, ...] = (
    ControlDef("SETPOINT_TEMPERATURE", "setpointTemp", "number", "setpoint",
               UnitOfTemperature.CELSIUS, 5, 35, 0.5, temperature=True),
    ControlDef("SETPOINT", "setpoint", "number", "setpoint",
               UnitOfTemperature.CELSIUS, 5, 35, 0.5, temperature=True),
    ControlDef("RW_VALUE", "rwValue", "number", "value", None, -1_000_000, 1_000_000, 0.01, box=True),
    ControlDef("PLAY_VOLUME", "playVolume", "number", "volume", PERCENTAGE),
    ControlDef("REC_VOLUME", "recVolume", "number", "microphone_volume", PERCENTAGE),
    ControlDef("PLAY_MUTE", "playMute", "switch", "mute"),
    ControlDef("REC_MUTE", "recMute", "switch", "microphone_mute"),
    ControlDef("VU_FN_FIREPLACE", "fn_fireplace", "switch", "fireplace_function"),
    ControlDef("SIGNAL", "isOn", "switch", "signal", needs_missing="ON_OFF"),
)


def control_defs(caps: set[str], platform: str) -> list[ControlDef]:
    return [
        d for d in CONTROL_DEFS
        if d.platform == platform and d.cap in caps and not (d.needs_missing and d.needs_missing in caps)
    ]


def state_type(dev_state: dict[str, Any], cap: str) -> str:
    """The state type to command a device with: the one it reports, else the documented one."""
    reported = dev_state.get("type")
    if isinstance(reported, str) and reported.startswith("STATE_") and reported != "STATE_DEVICE":
        return reported
    return STATE_TYPE_FOR.get(cap, "STATE_DEVICE")


def device_command(device_id: str, dev_state: dict[str, Any], cap: str, **values: Any) -> dict[str, Any]:
    return {"type": "CMD_DEVICE", "id": device_id,
            "state": {"type": state_type(dev_state, cap), **values}}
