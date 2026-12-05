"""Valves (VALVE, STATE_VALVE.openPct).

openPct is documented as 0.0 to 1.0 (state example 0.5, Modbus "scaled by 100"); the
capability table calls it a percentage. A valve that reports values above 1 is treated
as using 0 to 100, and is commanded in the same scale.
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.valve import ValveDeviceClass, ValveEntity, ValveEntityFeature
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .controls import device_command
from .coordinator import CozifyCoordinator
from .entity import CozifyEntity, setup_device_platform


def valve_position(dev_state: dict[str, Any], percent_scale: bool = False) -> int | None:
    raw = dev_state.get("openPct")
    if raw is None:
        return None
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    pct = value if (percent_scale or value > 1) else value * 100
    return max(0, min(100, round(pct)))


class CozifyValve(CozifyEntity, ValveEntity):
    _attr_name = None
    _attr_reports_position = True
    _attr_device_class = ValveDeviceClass.WATER
    _attr_supported_features = (
        ValveEntityFeature.OPEN | ValveEntityFeature.CLOSE | ValveEntityFeature.SET_POSITION
    )

    def __init__(self, coordinator: CozifyCoordinator, device_id: str) -> None:
        super().__init__(coordinator, device_id, "valve")
        self._percent_scale = False

    @property
    def current_valve_position(self) -> int | None:
        raw = self.dev_state.get("openPct")
        try:
            if raw is not None and float(raw) > 1:
                self._percent_scale = True
        except (TypeError, ValueError):
            pass
        return valve_position(self.dev_state, self._percent_scale)

    async def async_set_valve_position(self, position: int) -> None:
        value: float = float(position) if self._percent_scale else round(position / 100, 3)
        await self.coordinator.async_send(
            [device_command(self.device_id, self.dev_state, "VALVE", openPct=value)],
            {self.device_id: {"openPct": value}},
        )

    async def async_open_valve(self) -> None:
        await self.async_set_valve_position(100)

    async def async_close_valve(self) -> None:
        await self.async_set_valve_position(0)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    def build(c: CozifyCoordinator, dev_id: str) -> list[Any]:
        return [CozifyValve(c, dev_id)] if "VALVE" in c.capabilities(dev_id) else []

    setup_device_platform(hass, entry, async_add_entities, build)
