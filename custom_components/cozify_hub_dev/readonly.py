"""Read-only mirrors of controllable things.

When a hub is configured as read-only, the light/switch/climate/scene platforms
are not loaded at all. What would have been a switch, a light, a rule switch or
a thermostat setpoint is exposed as a plain (binary) sensor instead, so the
state stays visible to dashboards and automations but nothing in the UI can
write to the hub.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import UnitOfTemperature
from homeassistant.core import callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import CozifyCoordinator
from .entity import CozifyEntity, CozifyHubEntity, RuleNameMixin

POWER_CAPS = {"ON_OFF"}


def has_power(caps: set[str]) -> bool:
    return bool(caps & POWER_CAPS)


def has_setpoint(caps: set[str]) -> bool:
    return "CONTROL_TEMPERATURE" in caps and "AIRCON" not in caps


class PowerBinarySensor(CozifyEntity, BinarySensorEntity):
    """On/off state of a switch, socket or light (read-only)."""

    # Named by its device class (power).
    _attr_device_class = BinarySensorDeviceClass.POWER

    def __init__(self, coordinator: CozifyCoordinator, device_id: str) -> None:
        super().__init__(coordinator, device_id, "power")

    @property
    def is_on(self) -> bool | None:
        value = self.dev_state.get("isOn")
        return None if value is None else bool(value)


class SetpointSensor(CozifyEntity, SensorEntity):
    """Thermostat target temperature (read-only)."""

    _attr_translation_key = "target_temperature"
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    def __init__(self, coordinator: CozifyCoordinator, device_id: str) -> None:
        super().__init__(coordinator, device_id, "target_temperature")

    @property
    def native_value(self) -> float | None:
        return self.dev_state.get("targetTemp")


class RuleBinarySensor(RuleNameMixin, CozifyHubEntity, BinarySensorEntity):
    """Whether a hub rule is enabled (read-only)."""

    _attr_translation_key = "rule"
    _attr_icon = "mdi:script-text-outline"

    def __init__(self, coordinator: CozifyCoordinator, rule_id: str) -> None:
        super().__init__(coordinator, f"rule_state_{rule_id}")
        self.rule_id = rule_id
        self._sync_rule_name()

    @property
    def rule(self) -> dict[str, Any]:
        return self.coordinator.rules.get(self.rule_id, {})

    @callback
    def _handle_coordinator_update(self) -> None:
        self._sync_rule_name()
        super()._handle_coordinator_update()

    @property
    def available(self) -> bool:
        return super().available and self.rule_id in self.coordinator.rules

    @property
    def is_on(self) -> bool | None:
        value = self.rule.get("is_on")
        return None if value is None else bool(value)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        cfg = self.rule.get("config") or {}
        return {"rule_id": self.rule_id, "rule_type": cfg.get("configType")}


@callback
def add_rule_mirrors(entry, coordinator: CozifyCoordinator, async_add_entities: AddEntitiesCallback) -> None:
    known: set[str] = set()

    @callback
    def _sync() -> None:
        new = [r for r in coordinator.rules if r not in known]
        if new:
            known.update(new)
            async_add_entities([RuleBinarySensor(coordinator, r) for r in new])

    _sync()
    entry.async_on_unload(coordinator.async_add_listener(_sync))


# --- mirrors for curtains, valves, ventilation, air conditioners and writable values ---
from homeassistant.const import PERCENTAGE  # noqa: E402

from .controls import (  # noqa: E402
    AIRCON_MODES,
    FAN_SPEEDS,
    VU_MODES,
    ControlDef,
    control_defs,
)


class _Mirror(CozifyEntity, SensorEntity):
    def __init__(self, coordinator: CozifyCoordinator, device_id: str, key: str, translation_key: str) -> None:
        super().__init__(coordinator, device_id, key)
        self._attr_translation_key = translation_key


class CoverPositionSensor(_Mirror):
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_icon = "mdi:blinds"

    def __init__(self, coordinator: CozifyCoordinator, device_id: str, invert: bool) -> None:
        super().__init__(coordinator, device_id, "cover_position", "cover_position")
        self._invert = invert

    @property
    def native_value(self) -> int | None:
        from .cover import cover_position

        return cover_position(self.dev_state, self._invert)


class ValveOpeningSensor(_Mirror):
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_icon = "mdi:valve"

    def __init__(self, coordinator: CozifyCoordinator, device_id: str) -> None:
        super().__init__(coordinator, device_id, "valve_opening", "valve_opening")

    @property
    def native_value(self) -> int | None:
        from .valve import valve_position

        return valve_position(self.dev_state)


class VentilationModeSensor(_Mirror):
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = list(VU_MODES.values())
    _attr_icon = "mdi:hvac"

    def __init__(self, coordinator: CozifyCoordinator, device_id: str) -> None:
        super().__init__(coordinator, device_id, "ventilation_mode", "ventilation_mode")

    @property
    def native_value(self) -> str | None:
        try:
            return VU_MODES.get(int(self.dev_state.get("mode")))
        except (TypeError, ValueError):
            return None


class FanSpeedSensor(_Mirror):
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["off", *FAN_SPEEDS, "auto"]
    _attr_icon = "mdi:fan"

    def __init__(self, coordinator: CozifyCoordinator, device_id: str) -> None:
        super().__init__(coordinator, device_id, "fan_speed", "fan_speed")

    @property
    def native_value(self) -> str | None:
        try:
            code = int(self.dev_state.get("fanMode"))
        except (TypeError, ValueError):
            return None
        return self._attr_options[code] if 0 <= code < len(self._attr_options) else None


class AirconModeSensor(_Mirror):
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["off", *AIRCON_MODES]
    _attr_icon = "mdi:air-conditioner"

    def __init__(self, coordinator: CozifyCoordinator, device_id: str) -> None:
        super().__init__(coordinator, device_id, "aircon_mode", "aircon_mode")

    @property
    def native_value(self) -> str | None:
        if self.dev_state.get("isOn") is False:
            return "off"
        mode = self.dev_state.get("mode")
        return mode if mode in AIRCON_MODES else None


class ControlValueSensor(_Mirror):
    """A writable value (setpoint, volume, ...) shown read-only."""

    def __init__(self, coordinator: CozifyCoordinator, device_id: str, d: ControlDef) -> None:
        super().__init__(coordinator, device_id, f"value_{d.key}", d.translation_key)
        self._def = d
        self._attr_native_unit_of_measurement = d.unit
        if d.temperature:
            self._attr_device_class = SensorDeviceClass.TEMPERATURE

    @property
    def native_value(self) -> Any:
        return self.dev_state.get(self._def.key)


class ControlStateBinarySensor(CozifyEntity, BinarySensorEntity):
    """A writable on/off value (mute, fireplace function, ...) shown read-only."""

    def __init__(self, coordinator: CozifyCoordinator, device_id: str, d: ControlDef) -> None:
        super().__init__(coordinator, device_id, f"state_{d.key}")
        self._def = d
        self._attr_translation_key = d.translation_key

    @property
    def is_on(self) -> bool | None:
        value = self.dev_state.get(self._def.key)
        return None if value is None else bool(value)


def mirror_sensors(coordinator: CozifyCoordinator, device_id: str, invert_covers: bool) -> list:
    caps = coordinator.capabilities(device_id)
    out: list = []
    if "LIFT" in caps:
        out.append(CoverPositionSensor(coordinator, device_id, invert_covers))
    if "VALVE" in caps:
        out.append(ValveOpeningSensor(coordinator, device_id))
    if "VU" in caps:
        out.append(VentilationModeSensor(coordinator, device_id))
    if "FAN_MODE" in caps:
        out.append(FanSpeedSensor(coordinator, device_id))
    if "AIRCON" in caps:
        out += [AirconModeSensor(coordinator, device_id), SetpointSensor(coordinator, device_id)]
    out += [ControlValueSensor(coordinator, device_id, d) for d in control_defs(caps, "number")]
    return out


def mirror_binary_sensors(coordinator: CozifyCoordinator, device_id: str) -> list:
    caps = coordinator.capabilities(device_id)
    return [ControlStateBinarySensor(coordinator, device_id, d) for d in control_defs(caps, "switch")]
