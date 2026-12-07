"""Curated presentation for spec-defined attributes.

Everything the documentation defines but this table does not know still gets an
entity: a generic, diagnostic, disabled-by-default sensor/binary_sensor. That is
how the integration keeps up when the API documentation grows.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import homeassistant.const as _const
from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfPower,
    UnitOfPressure,
    UnitOfTemperature,
)

# Newer Home Assistant moved ppm to UnitOfRatio; keep working on older cores too.
CONCENTRATION_PARTS_PER_MILLION = (
    _const.UnitOfRatio.PARTS_PER_MILLION
    if hasattr(_const, "UnitOfRatio")
    else _const.CONCENTRATION_PARTS_PER_MILLION
)

# Capabilities that are covered by dedicated platforms; their writable
# attributes are controls, not sensors.
CONTROL_CAPABILITIES = {
    "ON_OFF", "CONTROL_LIGHT", "BRIGHTNESS", "COLOR_HS", "COLOR_TEMP", "TRANSITION",
    "COLOR_RGB", "COLOR_XY", "COLOR_LOOP", "CONTROL_TEMPERATURE", "LIFT", "TILT", "SHUTTER",
}


# Entity names. A definition is named in one of three ways:
#   * ``translation_key`` (+ ``placeholders``): the name comes from ``entity.<platform>.<key>.name`` in
#     strings.json and is translated by Home Assistant;
#   * neither ``name`` nor ``translation_key``: the device class names it (Home Assistant translates that);
#   * ``name``: a literal, only for the generic spec-driven entities, whose names come from the hub's
#     attribute names. They are data, not interface text, and stay as the hub reports them.
@dataclass(frozen=True)
class SensorDef:
    key: str
    name: str | None
    value: Callable[[dict[str, Any]], Any]
    device_class: SensorDeviceClass | None = None
    unit: str | None = None
    state_class: SensorStateClass | None = None
    category: EntityCategory | None = None
    enabled: bool = True
    precision: int | None = None
    translation_key: str | None = None
    placeholders: dict[str, str] | None = None


@dataclass(frozen=True)
class BinaryDef:
    key: str
    name: str | None
    value: Callable[[dict[str, Any]], Any]
    device_class: BinarySensorDeviceClass | None = None
    category: EntityCategory | None = None
    enabled: bool = True
    translation_key: str | None = None


def _get(k: str) -> Callable[[dict[str, Any]], Any]:
    return lambda s: s.get(k)


def _phase(k: str, i: int) -> Callable[[dict[str, Any]], Any]:
    def getter(s: dict[str, Any]) -> Any:
        v = s.get(k)
        return v[i] if isinstance(v, list) and len(v) > i else None

    return getter


M = SensorStateClass.MEASUREMENT
CURATED_SENSORS: dict[str, list[SensorDef]] = {
    "TEMPERATURE": [SensorDef("temperature", None, _get("temperature"),
        SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS, M)],
    "HUMIDITY": [SensorDef("humidity", None, _get("humidity"),
        SensorDeviceClass.HUMIDITY, PERCENTAGE, M)],
    "CO2": [SensorDef("co2", None, _get("co2Ppm"),
        SensorDeviceClass.CO2, CONCENTRATION_PARTS_PER_MILLION, M)],
    "PRESSURE": [SensorDef("pressure", None, _get("pressure"),
        SensorDeviceClass.PRESSURE, UnitOfPressure.PA, M)],
    "LUX": [SensorDef("lux", None, _get("lux"), SensorDeviceClass.ILLUMINANCE, "lx", M)],
    "ACTIVE_POWER": [SensorDef("active_power", None, _get("activePower"),
        SensorDeviceClass.POWER, UnitOfPower.WATT, M)],
    "ACTIVE_CURRENT": [SensorDef("active_current", None, _get("activeCurrent"),
        SensorDeviceClass.CURRENT, UnitOfElectricCurrent.AMPERE, M)],
    "MEASURE_POWER": [
        SensorDef("total_energy", None, _get("totalPower"), SensorDeviceClass.ENERGY,
                  UnitOfEnergy.KILO_WATT_HOUR, SensorStateClass.TOTAL_INCREASING),
        SensorDef("energy_today", None, _get("powerToday"), SensorDeviceClass.ENERGY,
                  UnitOfEnergy.KILO_WATT_HOUR, SensorStateClass.TOTAL, translation_key="energy_today"),
        SensorDef("energy_yesterday", None, _get("powerYesterday"),
                  SensorDeviceClass.ENERGY, UnitOfEnergy.KILO_WATT_HOUR, None, None, False,
                  translation_key="energy_yesterday"),
    ],
    "PHASE_P": [SensorDef(f"phase_power_{i+1}", None, _phase("phaseP", i),
        SensorDeviceClass.POWER, UnitOfPower.WATT, M, translation_key="phase_power",
        placeholders={"phase": str(i + 1)}) for i in range(3)],
    "PHASE_I": [SensorDef(f"phase_current_{i+1}", None, _phase("phaseI", i),
        SensorDeviceClass.CURRENT, UnitOfElectricCurrent.AMPERE, M, translation_key="phase_current",
        placeholders={"phase": str(i + 1)}) for i in range(3)],
    "PHASE_U": [SensorDef(f"phase_voltage_{i+1}", None, _phase("phaseU", i),
        SensorDeviceClass.VOLTAGE, UnitOfElectricPotential.VOLT, M, translation_key="phase_voltage",
        placeholders={"phase": str(i + 1)}) for i in range(3)],
    "BATTERY_U": [SensorDef("battery_voltage", None, _get("batteryV"),
        SensorDeviceClass.VOLTAGE, UnitOfElectricPotential.VOLT, M, EntityCategory.DIAGNOSTIC,
        translation_key="battery_voltage")],
    "CONTROL_TEMPERATURE": [SensorDef("heating_demand", None, _get("heatingDemand"),
        None, PERCENTAGE, M, translation_key="heating_demand")],
    # Generic analog value (e.g. a BACnet valve position). The hub gives no unit; the sensor
    # entity derives % from a "(%)" in the device name.
    "ANALOG_VALUE": [SensorDef("analog_value", None, _get("value"), None, None, M,
                               translation_key="analog_value")],
}

CURATED_BINARY: dict[str, list[BinaryDef]] = {
    "MOTION": [BinaryDef("motion", None, _get("motion"), BinarySensorDeviceClass.MOTION)],
    "CONTACT": [BinaryDef("contact", None, _get("open"), BinarySensorDeviceClass.OPENING,
                                 translation_key="contact")],
    "MOISTURE": [BinaryDef("moisture", None, _get("moisture"), BinarySensorDeviceClass.MOISTURE)],
    "SMOKE": [BinaryDef("smoke", None, _get("alert"), BinarySensorDeviceClass.SMOKE)],
    "TWILIGHT": [BinaryDef("twilight", None, _get("twilight"), BinarySensorDeviceClass.LIGHT,
                                  translation_key="twilight")],
    "SIREN": [BinaryDef("siren", None, _get("sirenOn"), BinarySensorDeviceClass.SOUND,
                                translation_key="siren")],
    "BATTERY_U": [BinaryDef("battery_low", None, _get("batteryLow"),
        BinarySensorDeviceClass.BATTERY, EntityCategory.DIAGNOSTIC, translation_key="battery_low")],
    "DEVICE": [BinaryDef("reachable", None, _get("reachable"),
        BinarySensorDeviceClass.CONNECTIVITY, EntityCategory.DIAGNOSTIC)],
}

# Capabilities whose attributes are fully represented by curated entities.
CURATED_ATTRS: dict[str, set[str]] = {
    "TEMPERATURE": {"temperature"}, "HUMIDITY": {"humidity"}, "CO2": {"co2Ppm"},
    "PRESSURE": {"pressure"}, "LUX": {"lux"}, "ACTIVE_POWER": {"activePower"},
    "ACTIVE_CURRENT": {"activeCurrent"},
    "MEASURE_POWER": {"totalPower", "powerToday", "powerYesterday"},
    "PHASE_P": {"phaseP"}, "PHASE_I": {"phaseI"}, "PHASE_U": {"phaseU"},
    "BATTERY_U": {"batteryV", "batteryLow"}, "MOTION": {"motion"}, "CONTACT": {"open"},
    "MOISTURE": {"moisture"}, "SMOKE": {"alert"}, "TWILIGHT": {"twilight"}, "SIREN": {"sirenOn"},
    "DEVICE": {"reachable"}, "CONTROL_TEMPERATURE": {"targetTemp", "heatingDemand"},
    "ANALOG_VALUE": {"value"},
    "GENERATE_ALERT": {"alert"}, "ON_OFF": {"isOn"}, "LIFT": {"liftPct"}, "TILT": {"tiltPct"},
    "COLOR_HS": {"hue", "saturation"}, "BRIGHTNESS": {"brightness"}, "COLOR_TEMP": {"temperature"},
    "TRANSITION": {"transitionMsec"}, "SHUTTER": {"motorStatus", "calibrating"},
}
