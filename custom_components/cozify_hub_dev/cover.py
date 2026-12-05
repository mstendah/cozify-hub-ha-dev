"""Curtains, blinds and shutters (LIFT / TILT / SHUTTER, STATE_SHUTTER)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.cover import (
    ATTR_POSITION,
    ATTR_TILT_POSITION,
    CoverDeviceClass,
    CoverEntity,
    CoverEntityFeature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_INVERT_COVERS
from .controls import COVER_CAPS, device_command
from .coordinator import CozifyCoordinator
from .entity import CozifyEntity, setup_device_platform


def cover_position(dev_state: dict[str, Any], invert: bool) -> int | None:
    """Home Assistant position (100 = open) from liftPct, optionally reversed."""
    raw = dev_state.get("liftPct")
    if raw is None:
        return None
    try:
        pct = max(0, min(100, round(float(raw))))
    except (TypeError, ValueError):
        return None
    return 100 - pct if invert else pct


class CozifyCover(CozifyEntity, CoverEntity):
    _attr_name = None

    def __init__(self, coordinator: CozifyCoordinator, device_id: str, invert: bool) -> None:
        super().__init__(coordinator, device_id, "cover")
        caps = coordinator.capabilities(device_id)
        self._lift = "LIFT" in caps
        self._tilt = "TILT" in caps
        self._invert = invert
        features = CoverEntityFeature.OPEN | CoverEntityFeature.CLOSE
        if self._lift:
            features |= CoverEntityFeature.SET_POSITION
        if self._tilt:
            features |= (CoverEntityFeature.SET_TILT_POSITION | CoverEntityFeature.OPEN_TILT
                         | CoverEntityFeature.CLOSE_TILT)
        self._attr_supported_features = features
        self._attr_device_class = CoverDeviceClass.SHUTTER if "SHUTTER" in caps else CoverDeviceClass.BLIND
        # A shutter without a position (e.g. 433 MHz Somfy) only knows what it was told.
        self._attr_assumed_state = not self._lift

    def _raw(self, position: int) -> int:
        return 100 - position if self._invert else position

    @property
    def current_cover_position(self) -> int | None:
        return cover_position(self.dev_state, self._invert) if self._lift else None

    @property
    def current_cover_tilt_position(self) -> int | None:
        value = self.dev_state.get("tiltPct")
        return None if value is None or not self._tilt else max(0, min(100, round(float(value))))

    @property
    def is_opening(self) -> bool | None:
        return self.dev_state.get("motorStatus") == 1

    @property
    def is_closing(self) -> bool | None:
        return self.dev_state.get("motorStatus") == -1

    @property
    def is_closed(self) -> bool | None:
        if self._lift:
            pos = self.current_cover_position
            return None if pos is None else pos == 0
        is_on = self.dev_state.get("isOn")  # open/close semantics
        return None if is_on is None else not is_on

    async def _set_lift(self, position: int) -> None:
        raw = self._raw(position)
        await self.coordinator.async_send(
            [device_command(self.device_id, self.dev_state, "LIFT", liftPct=raw)],
            {self.device_id: {"liftPct": raw}},
        )

    async def async_open_cover(self, **kwargs: Any) -> None:
        if self._lift:
            await self._set_lift(100)
        else:
            await self.coordinator.async_send(
                [{"type": "CMD_DEVICE_ON", "id": self.device_id}], {self.device_id: {"isOn": True}})

    async def async_close_cover(self, **kwargs: Any) -> None:
        if self._lift:
            await self._set_lift(0)
        else:
            await self.coordinator.async_send(
                [{"type": "CMD_DEVICE_OFF", "id": self.device_id}], {self.device_id: {"isOn": False}})

    async def async_set_cover_position(self, **kwargs: Any) -> None:
        await self._set_lift(int(kwargs[ATTR_POSITION]))

    async def async_set_cover_tilt_position(self, **kwargs: Any) -> None:
        tilt = int(kwargs[ATTR_TILT_POSITION])
        await self.coordinator.async_send(
            [device_command(self.device_id, self.dev_state, "TILT", tiltPct=tilt)],
            {self.device_id: {"tiltPct": tilt}},
        )

    async def async_open_cover_tilt(self, **kwargs: Any) -> None:
        await self.async_set_cover_tilt_position(**{ATTR_TILT_POSITION: 100})

    async def async_close_cover_tilt(self, **kwargs: Any) -> None:
        await self.async_set_cover_tilt_position(**{ATTR_TILT_POSITION: 0})


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    invert = bool(entry.options.get(CONF_INVERT_COVERS, False))

    def build(c: CozifyCoordinator, dev_id: str) -> list[Any]:
        return [CozifyCover(c, dev_id, invert)] if c.capabilities(dev_id) & COVER_CAPS else []

    setup_device_platform(hass, entry, async_add_entities, build)
