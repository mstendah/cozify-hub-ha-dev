"""Ventilation units and fans (VU and FAN_MODE, STATE_VENTILATION).

* VU: operating mode 0 stopped, 1 traveling, 2 away, 3 home, 4 boost (preset modes).
* FAN_MODE: 0 off, 1 min, 2 low, 3 medium, 4 high, 5 max (speed), 6 auto (preset).
A unit with both gets the modes as presets and the fan speed as a percentage.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.fan import FanEntity, FanEntityFeature
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util.percentage import ordered_list_item_to_percentage, percentage_to_ordered_list_item

from .controls import FAN_AUTO, FAN_OFF, FAN_SPEEDS, VU_MODES, device_command
from .coordinator import CozifyCoordinator
from .entity import CozifyEntity, setup_device_platform

VU_PRESETS = {name: code for code, name in VU_MODES.items() if code != 0}
AUTO = "auto"


class CozifyFan(CozifyEntity, FanEntity):
    _attr_name = None  # the device name; the key translates the preset modes
    _attr_translation_key = "ventilation"

    def __init__(self, coordinator: CozifyCoordinator, device_id: str) -> None:
        super().__init__(coordinator, device_id, "fan")
        caps = coordinator.capabilities(device_id)
        self._vu = "VU" in caps
        self._speed = "FAN_MODE" in caps
        presets: list[str] = list(VU_PRESETS) if self._vu else []
        if self._speed:
            presets.append(AUTO)
        self._attr_preset_modes = presets or None
        features = FanEntityFeature.TURN_ON | FanEntityFeature.TURN_OFF
        if self._speed:
            features |= FanEntityFeature.SET_SPEED
        if presets:
            features |= FanEntityFeature.PRESET_MODE
        self._attr_supported_features = features
        self._attr_speed_count = len(FAN_SPEEDS) if self._speed else 1

    def _int(self, key: str) -> int | None:
        try:
            value = self.dev_state.get(key)
            return None if value is None else int(value)
        except (TypeError, ValueError):
            return None

    @property
    def is_on(self) -> bool | None:
        if self._vu and (mode := self._int("mode")) is not None:
            return mode != 0
        fan = self._int("fanMode")
        return None if fan is None else fan != FAN_OFF

    @property
    def percentage(self) -> int | None:
        if not self._speed:
            return None
        fan = self._int("fanMode")
        if fan is None or fan == FAN_AUTO:
            return None
        if fan == FAN_OFF:
            return 0
        if 1 <= fan <= len(FAN_SPEEDS):
            return ordered_list_item_to_percentage(FAN_SPEEDS, FAN_SPEEDS[fan - 1])
        return None

    @property
    def preset_mode(self) -> str | None:
        if self._speed and self._int("fanMode") == FAN_AUTO:
            return AUTO
        if self._vu:
            mode = self._int("mode")
            return VU_MODES.get(mode) if mode else None
        return None

    async def _send(self, cap: str, **values: Any) -> None:
        await self.coordinator.async_send(
            [device_command(self.device_id, self.dev_state, cap, **values)], {self.device_id: values}
        )

    async def async_set_percentage(self, percentage: int) -> None:
        if percentage == 0:
            await self.async_turn_off()
            return
        speed = percentage_to_ordered_list_item(FAN_SPEEDS, percentage)
        await self._send("FAN_MODE", fanMode=FAN_SPEEDS.index(speed) + 1)

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        if preset_mode == AUTO and self._speed:
            await self._send("FAN_MODE", fanMode=FAN_AUTO)
        elif preset_mode in VU_PRESETS and self._vu:
            await self._send("VU", mode=VU_PRESETS[preset_mode])

    async def async_turn_on(
        self, percentage: int | None = None, preset_mode: str | None = None, **kwargs: Any
    ) -> None:
        if preset_mode:
            await self.async_set_preset_mode(preset_mode)
        elif percentage is not None and self._speed:
            await self.async_set_percentage(percentage)
        elif self._vu:
            await self._send("VU", mode=VU_PRESETS["home"])
        else:
            await self._send("FAN_MODE", fanMode=FAN_AUTO)

    async def async_turn_off(self, **kwargs: Any) -> None:
        if self._vu:
            await self._send("VU", mode=0)
        else:
            await self._send("FAN_MODE", fanMode=FAN_OFF)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    def build(c: CozifyCoordinator, dev_id: str) -> list[Any]:
        return [CozifyFan(c, dev_id)] if c.capabilities(dev_id) & {"VU", "FAN_MODE"} else []

    setup_device_platform(hass, entry, async_add_entities, build)
