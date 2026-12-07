"""Writable values: setpoints, read/write values and speaker volumes (see controls.CONTROL_DEFS)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .controls import ControlDef, control_defs, device_command
from .coordinator import CozifyCoordinator
from .entity import CozifyEntity, setup_device_platform


class CozifyNumber(CozifyEntity, NumberEntity):
    def __init__(self, coordinator: CozifyCoordinator, device_id: str, d: ControlDef) -> None:
        super().__init__(coordinator, device_id, f"set_{d.key}")
        self._def = d
        self._attr_translation_key = d.translation_key
        self._attr_native_unit_of_measurement = d.unit
        self._attr_native_min_value = d.minimum
        self._attr_native_max_value = d.maximum
        self._attr_native_step = d.step
        self._attr_mode = NumberMode.BOX if d.box else NumberMode.AUTO
        if d.temperature:
            self._attr_device_class = NumberDeviceClass.TEMPERATURE

    @property
    def native_value(self) -> float | None:
        value = self.dev_state.get(self._def.key)
        try:
            return None if value is None else float(value)
        except (TypeError, ValueError):
            return None

    async def async_set_native_value(self, value: float) -> None:
        out: float | int = int(value) if self._def.step >= 1 else float(value)
        await self.coordinator.async_send(
            [device_command(self.device_id, self.dev_state, self._def.cap, **{self._def.key: out})],
            {self.device_id: {self._def.key: out}},
        )


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    def build(c: CozifyCoordinator, dev_id: str) -> list[Any]:
        return [CozifyNumber(c, dev_id, d) for d in control_defs(c.capabilities(dev_id), "number")]

    setup_device_platform(hass, entry, async_add_entities, build)
