"""Thermostats (CONTROL_TEMPERATURE without AIRCON) and air conditioners (AIRCON)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.climate import (
    PRESET_NONE,
    SWING_HORIZONTAL,
    SWING_OFF,
    ClimateEntity,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .controls import AIRCON_FANS, AIRCON_MODES
from .coordinator import CozifyCoordinator
from .entity import CozifyEntity, setup_device_platform

# Home Assistant 2026.12 moved climate temperatures to a native API (the old names stop
# working in 2027.11). Provide whichever API the running core has, so neither old nor new
# cores log deprecation warnings.
NATIVE_TEMPERATURE_API = hasattr(ClimateEntity, "native_current_temperature")


class _ThermostatTemperatures:
    """Temperature readings shared by both climate APIs."""

    def _current(self: CozifyEntity) -> float | None:  # type: ignore[misc]
        return self.dev_state.get("temperature")

    def _target(self: CozifyEntity) -> float | None:  # type: ignore[misc]
        return self.dev_state.get("targetTemp")


if NATIVE_TEMPERATURE_API:

    class _TemperatureApi(_ThermostatTemperatures):
        @property
        def native_current_temperature(self) -> float | None:
            return self._current()

        @property
        def native_target_temperature(self) -> float | None:
            return self._target()

else:

    class _TemperatureApi(_ThermostatTemperatures):  # type: ignore[no-redef]
        @property
        def current_temperature(self) -> float | None:
            return self._current()

        @property
        def target_temperature(self) -> float | None:
            return self._target()


class CozifyThermostat(_TemperatureApi, CozifyEntity, ClimateEntity):
    _attr_name = None
    if NATIVE_TEMPERATURE_API:
        _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    else:
        _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_hvac_modes = [HVACMode.HEAT]
    _attr_hvac_mode = HVACMode.HEAT
    _attr_supported_features = ClimateEntityFeature.TARGET_TEMPERATURE
    _attr_min_temp = 5.0
    _attr_max_temp = 35.0
    _attr_target_temperature_step = 0.5

    def __init__(self, coordinator: CozifyCoordinator, device_id: str) -> None:
        super().__init__(coordinator, device_id, "climate")

    @property
    def hvac_action(self) -> HVACAction | None:
        demand = self.dev_state.get("heatingDemand")
        if demand is None:
            return None
        return HVACAction.HEATING if demand > 0 else HVACAction.IDLE

    async def async_set_temperature(self, **kwargs: Any) -> None:
        if (target := kwargs.get(ATTR_TEMPERATURE)) is None:
            return
        await self.coordinator.async_send(
            [{"type": "CMD_DEVICE", "id": self.device_id,
              "state": {"type": "STATE_THERMOSTAT", "targetTemp": float(target)}}],
            {self.device_id: {"targetTemp": float(target)}},
        )


AIRCON_TO_HVAC = {
    "auto": HVACMode.AUTO, "cool": HVACMode.COOL, "dry": HVACMode.DRY,
    "heat": HVACMode.HEAT, "lowheat": HVACMode.HEAT,
}
LOW_HEAT = "low_heat"


class CozifyAircon(_TemperatureApi, CozifyEntity, ClimateEntity):
    """Air conditioner / heat pump controlled by the hub (AIRCON, STATE_AIRCON).

    The device-level ``mode_capabilities`` list (AIRPATROL_CAPABILITY objects) says
    which modes, fan settings, temperature range and swing the model supports; only
    those are offered. Commands carry the whole desired state, as an IR unit needs it.
    """

    _attr_name = None  # the device name; the key translates the low heat preset and the fan modes
    _attr_translation_key = "aircon"
    if NATIVE_TEMPERATURE_API:
        _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    else:
        _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_target_temperature_step = 1.0

    def __init__(self, coordinator: CozifyCoordinator, device_id: str) -> None:
        super().__init__(coordinator, device_id, "climate")

    # -- capabilities of this model ------------------------------------------------
    def _profiles(self) -> list[dict[str, Any]]:
        caps = self.device.get("mode_capabilities") or []
        return [c for c in caps if isinstance(c, dict)]

    def _modes(self) -> list[str]:
        found: list[str] = []
        for prof in self._profiles():
            for mode in prof.get("modes") or []:
                if mode in AIRCON_MODES and mode not in found:
                    found.append(mode)
        return found or ["auto", "cool", "dry", "heat"]

    def _profile(self) -> dict[str, Any]:
        mode = self.dev_state.get("mode")
        for prof in self._profiles():
            if mode in (prof.get("modes") or []):
                return prof
        return self._profiles()[0] if self._profiles() else {}

    @property
    def hvac_modes(self) -> list[HVACMode]:
        modes = [HVACMode.OFF]
        for m in self._modes():
            hvac = AIRCON_TO_HVAC[m]
            if hvac not in modes:
                modes.append(hvac)
        return modes

    @property
    def hvac_mode(self) -> HVACMode | None:
        if self.dev_state.get("isOn") is False:
            return HVACMode.OFF
        return AIRCON_TO_HVAC.get(self.dev_state.get("mode"))

    @property
    def preset_modes(self) -> list[str] | None:
        return [PRESET_NONE, LOW_HEAT] if "lowheat" in self._modes() and "heat" in self._modes() else None

    @property
    def preset_mode(self) -> str | None:
        if not self.preset_modes:
            return None
        return LOW_HEAT if self.dev_state.get("mode") == "lowheat" else PRESET_NONE

    @property
    def fan_modes(self) -> list[str] | None:
        fans = [f for f in (self._profile().get("fan") or AIRCON_FANS) if isinstance(f, str)]
        return fans or None

    @property
    def fan_mode(self) -> str | None:
        return self.dev_state.get("fan")

    @property
    def swing_modes(self) -> list[str] | None:
        return [SWING_OFF, SWING_HORIZONTAL] if self._profile().get("hswing") else None

    @property
    def swing_mode(self) -> str | None:
        if not self.swing_modes:
            return None
        return SWING_HORIZONTAL if self.dev_state.get("hswing") else SWING_OFF

    @property
    def supported_features(self) -> ClimateEntityFeature:
        features = (ClimateEntityFeature.TARGET_TEMPERATURE | ClimateEntityFeature.TURN_ON
                    | ClimateEntityFeature.TURN_OFF)
        if self.fan_modes:
            features |= ClimateEntityFeature.FAN_MODE
        if self.swing_modes:
            features |= ClimateEntityFeature.SWING_MODE
        if self.preset_modes:
            features |= ClimateEntityFeature.PRESET_MODE
        return features

    @property
    def min_temp(self) -> float:
        return float(self._profile().get("tempMin") or 16)

    @property
    def max_temp(self) -> float:
        return float(self._profile().get("tempMax") or 30)

    # -- commands ---------------------------------------------------------------------
    async def _send(self, **changes: Any) -> None:
        st = self.dev_state
        desired = {
            "isOn": st.get("isOn", True), "mode": st.get("mode"), "fan": st.get("fan"),
            "targetTemp": st.get("targetTemp"), "hswing": st.get("hswing"),
        }
        desired.update(changes)
        state = {"type": "STATE_AIRCON", **{k: v for k, v in desired.items() if v is not None}}
        await self.coordinator.async_send(
            [{"type": "CMD_DEVICE", "id": self.device_id, "state": state}],
            {self.device_id: {k: v for k, v in changes.items()}},
        )

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        if hvac_mode == HVACMode.OFF:
            await self._send(isOn=False)
            return
        wanted = next((m for m in self._modes() if AIRCON_TO_HVAC[m] == hvac_mode and m != "lowheat"), None)
        wanted = wanted or next((m for m in self._modes() if AIRCON_TO_HVAC[m] == hvac_mode), None)
        if wanted:
            await self._send(isOn=True, mode=wanted)

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        await self._send(isOn=True, mode="lowheat" if preset_mode == LOW_HEAT else "heat")

    async def async_turn_on(self) -> None:
        await self._send(isOn=True)

    async def async_turn_off(self) -> None:
        await self._send(isOn=False)

    async def async_set_fan_mode(self, fan_mode: str) -> None:
        await self._send(fan=fan_mode)

    async def async_set_swing_mode(self, swing_mode: str) -> None:
        await self._send(hswing=swing_mode == SWING_HORIZONTAL)

    async def async_set_temperature(self, **kwargs: Any) -> None:
        changes: dict[str, Any] = {}
        if (target := kwargs.get(ATTR_TEMPERATURE)) is not None:
            changes["targetTemp"] = float(target)
        if (mode := kwargs.get("hvac_mode")) is not None:
            await self.async_set_hvac_mode(mode)
        if changes:
            await self._send(**changes)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    def build(c: CozifyCoordinator, dev_id: str) -> list[Any]:
        caps = c.capabilities(dev_id)
        if "AIRCON" in caps:
            return [CozifyAircon(c, dev_id)]
        if "CONTROL_TEMPERATURE" in caps:
            return [CozifyThermostat(c, dev_id)]
        return []

    setup_device_platform(hass, entry, async_add_entities, build)
