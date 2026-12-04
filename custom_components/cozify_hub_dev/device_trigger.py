"""Device triggers on the hub device: hub scenes and hub rules in the automation editor.

"When the Cozify app switches on the scene Away" or "when someone disables the rule
Night heating" can be picked in Home Assistant's automation editor under the hub device.
They fire on the ``cozify_hub_dev_event`` bus event, so they work in read-only mode too.
The trigger remembers the scene/rule id, so renaming it in the hub does not break it.
"""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.components.device_automation import DEVICE_TRIGGER_BASE_SCHEMA
from homeassistant.components.homeassistant.triggers import event as event_trigger
from homeassistant.const import CONF_DEVICE_ID, CONF_DOMAIN, CONF_PLATFORM, CONF_TYPE
from homeassistant.core import CALLBACK_TYPE, HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.trigger import TriggerActionType, TriggerInfo
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN, EVENT_HUB

CONF_SUBTYPE = "subtype"
CONF_OBJECT_ID = "object_id"

SCENE_TRIGGERS = ("scene_activated", "scene_deactivated")
RULE_TRIGGERS = ("rule_enabled", "rule_disabled")
TRIGGER_TYPES = (*SCENE_TRIGGERS, *RULE_TRIGGERS)

TRIGGER_SCHEMA = DEVICE_TRIGGER_BASE_SCHEMA.extend(
    {
        vol.Required(CONF_TYPE): vol.In(TRIGGER_TYPES),
        vol.Required(CONF_SUBTYPE): str,
        vol.Required(CONF_OBJECT_ID): str,
    }
)


def _hub_of_device(hass: HomeAssistant, device_id: str) -> tuple[str, Any] | None:
    """(hub id, coordinator or None) when the device is a Cozify hub device."""
    device = dr.async_get(hass).async_get(device_id)
    if device is None:
        return None
    hub_id = next((ident for dom, ident in device.identifiers if dom == DOMAIN and "_" not in ident), None)
    if hub_id is None:
        return None
    for entry_id in device.config_entries:
        entry = hass.config_entries.async_get_entry(entry_id)
        if entry and entry.domain == DOMAIN:
            return hub_id, getattr(entry, "runtime_data", None)
    return hub_id, None


async def async_get_triggers(hass: HomeAssistant, device_id: str) -> list[dict[str, Any]]:
    found = _hub_of_device(hass, device_id)
    if found is None or found[1] is None:
        return []
    coordinator = found[1]
    base = {CONF_PLATFORM: "device", CONF_DOMAIN: DOMAIN, CONF_DEVICE_ID: device_id}
    triggers: list[dict[str, Any]] = []
    scenes = {sid: sc.get("name") or sid for sid, sc in coordinator.scenes.items()}
    rules = {rid: (r.get("config") or {}).get("name") or rid for rid, r in coordinator.rules.items()}
    for kinds, names in ((SCENE_TRIGGERS, scenes), (RULE_TRIGGERS, rules)):
        for obj_id, label in _labels(names):
            triggers += [{**base, CONF_TYPE: t, CONF_SUBTYPE: label, CONF_OBJECT_ID: obj_id} for t in kinds]
    return triggers


def _labels(names: dict[str, str]) -> list[tuple[str, str]]:
    """(id, label) sorted by name; same-named objects get a short id suffix to tell them apart."""
    counts: dict[str, int] = {}
    for name in names.values():
        counts[name] = counts.get(name, 0) + 1
    out = [(oid, f"{name} ({oid[:4]})" if counts[name] > 1 else name) for oid, name in names.items()]
    return sorted(out, key=lambda kv: kv[1].lower())


async def async_attach_trigger(
    hass: HomeAssistant,
    config: ConfigType,
    action: TriggerActionType,
    trigger_info: TriggerInfo,
) -> CALLBACK_TYPE:
    found = _hub_of_device(hass, config[CONF_DEVICE_ID])
    if found is None:
        raise vol.Invalid("not a Cozify hub device")
    event_config = event_trigger.TRIGGER_SCHEMA(
        {
            event_trigger.CONF_PLATFORM: "event",
            event_trigger.CONF_EVENT_TYPE: EVENT_HUB,
            event_trigger.CONF_EVENT_DATA: {
                "hub_id": found[0],
                "type": config[CONF_TYPE],
                "object_id": config[CONF_OBJECT_ID],
            },
        }
    )
    return await event_trigger.async_attach_trigger(
        hass, event_config, action, trigger_info, platform_type="device"
    )
