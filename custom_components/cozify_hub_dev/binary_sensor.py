"""Binary sensors from curated definitions plus spec-driven fallbacks."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from . import spec
from .const import APPLIANCE_SCHEMA_VERSION
from .coordinator import CozifyCoordinator
from .entity import CozifyEntity, setup_device_platform
from .entity_defs import CONTROL_CAPABILITIES, CURATED_ATTRS, CURATED_BINARY, BinaryDef
from .readonly import PowerBinarySensor, add_rule_mirrors, has_power, mirror_binary_sensors
from .sensor import _humanize


class CozifyBinarySensor(CozifyEntity, BinarySensorEntity):
    def __init__(self, coordinator: CozifyCoordinator, device_id: str, d: BinaryDef) -> None:
        super().__init__(coordinator, device_id, d.key)
        self._def = d
        if d.translation_key:
            self._attr_translation_key = d.translation_key
        elif d.name is not None:
            self._attr_name = d.name  # generic spec-driven sensor: the name is data from the hub
        # else: no name and no key: the device class names the entity (translated by Home Assistant)
        self._attr_device_class = d.device_class
        self._attr_entity_category = d.category
        self._attr_entity_registry_enabled_default = d.enabled

    @property
    def available(self) -> bool:
        # Connectivity must stay available when the device is unreachable.
        if self._def.key == "reachable":
            return self.coordinator.last_update_success and self.device_id in self.coordinator.devices
        return super().available

    @property
    def is_on(self) -> bool | None:
        value = self._def.value(self.dev_state)
        return None if value is None else bool(value)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        # When a device stops answering, say when the hub last heard from it. Only then:
        # lastSeen changes on every report of a reachable device and would flood the recorder.
        if self._def.key != "reachable" or self.dev_state.get("reachable") is not False:
            return None
        try:
            seen = dt_util.utc_from_timestamp(int(self.dev_state["lastSeen"]) / 1000)
        except (KeyError, TypeError, ValueError):
            return None
        return {"last_seen": seen.isoformat()}


class ApplianceRunningSensor(CozifyEntity, BinarySensorEntity):
    """Whether the appliance behind a selected hub device runs (ground truth for Cozify HAN)."""

    _attr_translation_key = "appliance_running"
    _attr_device_class = BinarySensorDeviceClass.RUNNING
    _attr_icon = "mdi:washing-machine"

    def __init__(self, coordinator: CozifyCoordinator, device_id: str) -> None:
        super().__init__(coordinator, device_id, "appliance_running")

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.coordinator.appliances.entity_ids[self.device_id] = self.entity_id

    async def async_will_remove_from_hass(self) -> None:
        self.coordinator.appliances.entity_ids.pop(self.device_id, None)
        await super().async_will_remove_from_hass()

    @property
    def is_on(self) -> bool | None:
        return self.coordinator.appliances.is_running(self.device_id)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        st = self.coordinator.appliances.states.get(self.device_id)
        attrs: dict[str, Any] = {
            "appliance": self.device.get("name") or self.device_id,
            "signal_schema": APPLIANCE_SCHEMA_VERSION,
        }
        if st is None:
            return attrs
        attrs["source"] = st.source
        attrs["running_since"] = (
            datetime.fromtimestamp(st.since, UTC).isoformat() if st.running and st.since else None
        )
        attrs.update(st.last_run)
        return attrs


def _remove_deselected_appliances(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Drop appliance sensors of devices that are no longer selected in the options."""
    coordinator: CozifyCoordinator = entry.runtime_data
    keep = {f"{coordinator.client.hub_id}_{d}_appliance_running" for d in coordinator.appliances.device_ids}
    registry = er.async_get(hass)
    for ent in er.async_entries_for_config_entry(registry, entry.entry_id):
        if ent.domain == "binary_sensor" and ent.unique_id.endswith("_appliance_running") and ent.unique_id not in keep:
            registry.async_remove(ent.entity_id)


def _defs_for(coordinator: CozifyCoordinator, device_id: str) -> list[BinaryDef]:
    caps = coordinator.capabilities(device_id)
    state = coordinator.devices[device_id].get("state") or {}
    defs: list[BinaryDef] = []
    used: set[str] = set()
    for cap in sorted(caps):
        for d in CURATED_BINARY.get(cap, []):
            if d.key in {"smoke"} and "GENERATE_ALERT" in caps and "SMOKE" not in caps:
                continue
            defs.append(d)
        used |= CURATED_ATTRS.get(cap, set())
    for cap in sorted(caps):
        if cap in CONTROL_CAPABILITIES or not spec.is_known_capability(cap):
            continue
        for attr in spec.capability_attributes(cap):
            key = spec.state_key(attr["path"])
            if key is None or attr.get("writable") or key in used or attr.get("type") != "boolean":
                continue
            if key not in state or key in {"alert", "isOn"}:
                continue
            used.add(key)
            # Generic spec-driven fallback: the name comes from the hub's attribute name (data, not UI text).
            defs.append(
                BinaryDef(f"x_{key}", _humanize(key), (lambda k: lambda s: s.get(k))(key),
                          None, EntityCategory.DIAGNOSTIC, False)
            )
    return defs


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    from . import is_read_only

    read_only = is_read_only(entry)

    def build(c: CozifyCoordinator, dev_id: str) -> list:
        ents: list = [CozifyBinarySensor(c, dev_id, d) for d in _defs_for(c, dev_id)]
        if read_only and has_power(c.capabilities(dev_id)):
            ents.append(PowerBinarySensor(c, dev_id))
        if read_only:
            ents += mirror_binary_sensors(c, dev_id)
        if dev_id in c.appliances.device_ids:
            ents.append(ApplianceRunningSensor(c, dev_id))
        return ents

    setup_device_platform(hass, entry, async_add_entities, build)
    _remove_deselected_appliances(hass, entry)
    if read_only:
        add_rule_mirrors(entry, entry.runtime_data, async_add_entities)
