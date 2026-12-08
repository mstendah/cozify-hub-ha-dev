"""Shared entity helpers."""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import translation
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo, format_mac
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import UNDEFINED
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import hub_mac
from .const import CONF_ENTITY_NAMES, DOMAIN, MANUFACTURER, NAMES_ENGLISH, NAMES_LANGUAGE, SIGNAL_NEW_DEVICES
from .coordinator import CozifyCoordinator


# Home Assistant 2026.8 links child devices by device registry id (`via_device_id`);
# the identifier tuple (`via_device`) is deprecated and stops working in 2027.8.
def _supports_via_device_id() -> bool:
    try:
        return "via_device_id" in getattr(DeviceInfo, "__annotations__", {})
    except Exception:  # noqa: BLE001 - annotations of a core class must never break setup
        return False


SUPPORTS_VIA_DEVICE_ID = _supports_via_device_id()


def hub_device_kwargs(coordinator: CozifyCoordinator) -> dict[str, Any]:
    """Hub device fields as a plain dict (device infos must not be unpacked since HA 2026.12)."""
    client = coordinator.client
    mac = hub_mac(client.hub_id)
    return {
        "identifiers": {(DOMAIN, client.hub_id)},
        "connections": {(CONNECTION_NETWORK_MAC, format_mac(mac))} if mac else set(),
        "name": client.name or "Cozify HUB",
        "manufacturer": MANUFACTURER,
        "model": "Cozify HUB",
        "sw_version": client.version,
    }


def hub_device_info(coordinator: CozifyCoordinator) -> DeviceInfo:
    return DeviceInfo(**hub_device_kwargs(coordinator))


class EntityNamesMixin:
    """Names of the entities follow the ``entity_names`` option: English (the default) or the language of Home Assistant.

    Home Assistant already makes entity ids from the English names whatever its language is; this makes the
    displayed name English too, unless the user chose their own language. Names the user typed (a rule, a device,
    a renamed entity) are never touched. Changing the option reloads the integration.
    """

    def _english(self) -> tuple[Any, Any] | None:
        data = getattr(self, "platform_data", None)
        if not data:
            return None
        key = f"component.{data.domain}.entity_component.{self.device_class or '_'}.name"  # type: ignore[attr-defined]
        english = translation.async_get_cached_translations(self.hass, "en", "entity_component", data.domain)  # type: ignore[attr-defined]
        device_class_name = english.get(key) if self.has_entity_name else None  # type: ignore[attr-defined]
        return device_class_name, data.default_language_platform_translations  # type: ignore[attr-defined]

    def _name_internal(self, device_class_name, platform_translations):
        entry = getattr(self.coordinator, "config_entry", None)  # type: ignore[attr-defined]
        english = entry is None or entry.options.get(CONF_ENTITY_NAMES, NAMES_ENGLISH) != NAMES_LANGUAGE
        eng = self._english() if english else None
        if eng:
            device_class_name, platform_translations = eng
        return super()._name_internal(device_class_name, platform_translations)  # type: ignore[misc]

    @property
    def suggested_object_id(self) -> str | None:
        """The entity id always comes from the English name, whatever the option or language."""
        eng = self._english()
        if not eng or not self.has_entity_name:  # type: ignore[attr-defined]
            return super().suggested_object_id  # type: ignore[misc]
        name = super()._name_internal(*eng)  # type: ignore[misc]
        if name is UNDEFINED or name is None:
            return super().suggested_object_id  # type: ignore[misc]
        return name


class CozifyEntity(EntityNamesMixin, CoordinatorEntity[CozifyCoordinator]):
    """Entity bound to one Cozify device."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: CozifyCoordinator, device_id: str, key: str) -> None:
        super().__init__(coordinator)
        self.device_id = device_id
        self._key = key
        self._attr_unique_id = f"{coordinator.client.hub_id}_{device_id}_{key}"

    @property
    def device(self) -> dict[str, Any]:
        return self.coordinator.devices.get(self.device_id, {})

    @property
    def dev_state(self) -> dict[str, Any]:
        return self.device.get("state") or {}

    @property
    def available(self) -> bool:
        return (
            super().available
            and self.device_id in self.coordinator.devices
            and bool(self.dev_state.get("reachable", True))
        )

    @property
    def device_info(self) -> DeviceInfo:
        dev = self.device
        info: dict[str, Any] = {
            "identifiers": {(DOMAIN, f"{self.coordinator.client.hub_id}_{self.device_id}")},
            "name": dev.get("name") or self.device_id,
            "manufacturer": dev.get("manufacturer") or MANUFACTURER,
            "model": dev.get("model"),
            "suggested_area": self.coordinator.suggested_area(dev),
        }
        hub_device_id = self.coordinator.hub_device_id
        if SUPPORTS_VIA_DEVICE_ID and hub_device_id:
            info["via_device_id"] = hub_device_id
        else:
            info["via_device"] = (DOMAIN, self.coordinator.client.hub_id)
        return DeviceInfo(**info)


class CozifyHubEntity(EntityNamesMixin, CoordinatorEntity[CozifyCoordinator]):
    """Entity that belongs to the hub itself (rules, scenes, diagnostics)."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: CozifyCoordinator, key: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.client.hub_id}_{key}"

    @property
    def device_info(self) -> DeviceInfo:
        return hub_device_info(self.coordinator)


class RuleNameMixin:
    """Entity named "<Rule prefix>: <the user's rule name>".

    The fixed prefix comes from the entity translations (the entity sets ``_attr_translation_key =
    "rule"``; placeholder ``name``); the rule name is the user's own text from the hub and is kept as it is. The name is
    refreshed whenever the hub renames the rule.
    """

    rule_id: str
    coordinator: CozifyCoordinator

    def _rule_label(self) -> str:
        cfg = self.coordinator.rules.get(self.rule_id, {}).get("config") or {}
        return str(cfg.get("name") or self.rule_id)

    def _sync_rule_name(self) -> None:
        label = self._rule_label()
        if getattr(self, "_label_shown", None) == label:
            return
        self._label_shown = label
        self._attr_translation_placeholders = {"name": label}
        # `name` is a cached property: drop the cached text so the new rule name is used.
        with contextlib.suppress(AttributeError):
            del self.name  # type: ignore[attr-defined]


def setup_device_platform(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
    build: Callable[[CozifyCoordinator, str], list[Any]],
) -> None:
    """Add entities for existing devices and for devices that appear later."""
    coordinator: CozifyCoordinator = entry.runtime_data
    added: set[str] = set()

    @callback
    def _add(device_ids: set[str] | None = None) -> None:
        ids = device_ids if device_ids is not None else set(coordinator.devices)
        entities: list[Any] = []
        for dev_id in ids:
            if dev_id in added or dev_id not in coordinator.devices:
                continue
            added.add(dev_id)
            entities.extend(build(coordinator, dev_id))
        if entities:
            async_add_entities(entities)

    _add()
    entry.async_on_unload(
        async_dispatcher_connect(hass, SIGNAL_NEW_DEVICES.format(coordinator.client.hub_id), _add)
    )
