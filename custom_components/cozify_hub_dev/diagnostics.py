"""Diagnostics with secrets redacted."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import controls, spec
from .api import token_expiry
from .const import (
    CONF_APPLIANCE_DEVICES,
    CONF_CLOUD_TOKEN,
    CONF_EMAIL,
    CONF_HOST,
    CONF_HUB_ID,
    CONF_HUB_KEY,
    CONF_HUB_NAME,
)

TO_REDACT = {
    CONF_CLOUD_TOKEN, CONF_HUB_KEY, CONF_EMAIL, CONF_HOST, CONF_HUB_NAME, CONF_HUB_ID,
    "cozify_uuid", "client_id", "email",
}

# Capabilities of the families built from the API documentation and not yet verified on real devices
# (curtains, valves, ventilation, air conditioners, setpoints). Their raw state is wanted when a new type is reported.
BETA_CAPS = frozenset(controls.DEDICATED_CAPS | {d.cap for d in controls.CONTROL_DEFS})


class Anonymizer:
    """Stable placeholders for ids and user-written names (devices, rooms, scenes, rules, hub).

    Numbering follows the sorted original ids, so the same installation gives the same
    placeholders in every download. The originals never reach the output.

    ``keep`` lists kinds of names that scrub() leaves alone ("devices", "scenes", "rules"): the problem
    report sends those on purpose unless the user turns that off. Room and hub names are always scrubbed.
    """

    def __init__(self, c, keep: frozenset[str] | set[str] = frozenset()) -> None:
        self._ids: dict[str, str] = {}
        self._names: set[str] = set()
        for prefix, label, store in (
            ("dev", "Device", c.devices), ("room", "Room", c.rooms),
            ("scene", "Scene", c.scenes), ("rule", "Rule", c.rules),
        ):
            for n, key in enumerate(sorted(store), 1):
                self._ids[key] = f"{prefix}-{n}"
                self._ids[f"label:{key}"] = f"{label} {n}"
        if "devices" not in keep:
            for dev in c.devices.values():
                self._names.add(dev.get("name"))
        for room in c.rooms.values():
            self._names.add(room.get("name"))
        if "scenes" not in keep:
            for sc in c.scenes.values():
                self._names.add(sc.get("name"))
        if "rules" not in keep:
            for rule in c.rules.values():
                self._names.add((rule.get("config") or {}).get("name"))
        self._names.add(getattr(c.client, "name", None))
        names = {n.strip() for n in self._names if isinstance(n, str)}
        # Long names are replaced wherever they occur; short ones (3 or 4 characters, such as a room called
        # "Hall") only as whole words, so that they cannot damage values like "heat". Shorter ones are left.
        self._names = {n for n in names if len(n) >= 5}
        short = sorted((n for n in names if 3 <= len(n) < 5), key=len, reverse=True)
        self._short = (
            re.compile(r"(?<!\w)(?:" + "|".join(re.escape(n) for n in short) + r")(?!\w)", re.IGNORECASE)
            if short else None
        )

    def id(self, key: str) -> str:
        return self._ids.get(key, "unknown")

    def label(self, key: str) -> str:
        return self._ids.get(f"label:{key}", "Unknown")

    def scrub(self, value: Any) -> Any:
        """Copy of a raw value with any user-written name found in a string replaced."""
        if isinstance(value, dict):
            return {k: self.scrub(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self.scrub(v) for v in value]
        if isinstance(value, str):
            for name in self._names:
                value = value.replace(name, "[name]")
            if self._short is not None:
                value = self._short.sub("[name]", value)
        return value


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry) -> dict[str, Any]:
    c = entry.runtime_data
    anon = Anonymizer(c)
    unknown_caps: dict[str, int] = {}
    unsupported: dict[str, list[str]] = {}
    for dev_id, dev in c.devices.items():
        caps = set((dev.get("capabilities") or {}).get("values", []))
        for cap in caps:
            if not spec.is_known_capability(cap):
                unknown_caps[cap] = unknown_caps.get(cap, 0) + 1
        if caps & {"RECORD_VIDEO", "PLAY", "PAUSE"}:
            unsupported.setdefault(str(dev.get("type")), []).append(anon.label(dev_id))
    return {
        "entry": async_redact_data(dict(entry.data), TO_REDACT),
        "options": _options(entry.options, anon),
        "hub": {"version": c.client.version, "features": c.client.features, "local": c.client.is_local},
        "spec_revision": spec.docs_revision(),
        # When the credentials expire (never the credentials themselves).
        "auth": {
            "cloud_token_expires": _expiry(c.client.cloud_token),
            "hub_key_expires": _expiry(c.client.hub_key),
        },
        "counts": {
            "devices": len(c.devices),
            "rules": len(c.rules),
            "scenes": len(c.scenes),
            "rooms": len(c.rooms),
        },
        "capabilities_not_in_spec": unknown_caps,
        "device_types_without_dedicated_platform": unsupported,
        "devices": {
            anon.id(k): {"type": v.get("type"), "model": v.get("model"),
                "capabilities": (v.get("capabilities") or {}).get("values"),
                "state_keys": sorted((v.get("state") or {}).keys())}
            for k, v in sorted(c.devices.items(), key=lambda kv: anon.id(kv[0]))
        },
        # Devices of the families built from the API documentation, with their full raw state.
        "beta_devices": anonymous_beta_devices(c, anon),
    }


def _options(options, anon: Anonymizer) -> dict[str, Any]:
    out = async_redact_data(dict(options), TO_REDACT)
    if CONF_APPLIANCE_DEVICES in out:
        out[CONF_APPLIANCE_DEVICES] = [anon.id(d) for d in out[CONF_APPLIANCE_DEVICES] or []]
    return out


def anonymous_beta_devices(c, anon: Anonymizer | None = None) -> list[dict[str, Any]]:
    """Devices of the families built from the API documentation with their raw state, anonymised."""
    anon = anon or Anonymizer(c)
    return [_beta_device(anon, c, dev_id, dev) for dev_id, dev in sorted(c.devices.items())
            if set((dev.get("capabilities") or {}).get("values", [])) & BETA_CAPS]


def _beta_device(anon: Anonymizer, c, dev_id: str, dev: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {
        "label": anon.label(dev_id),
        "id": anon.id(dev_id),
        "room": anon.label(room_id) if (room_id := next(iter(dev.get("room") or []), None)) in c.rooms else None,
        "manufacturer": dev.get("manufacturer"),
        "model": dev.get("model"),
        "type": dev.get("type"),
        "capabilities": sorted((dev.get("capabilities") or {}).get("values", [])),
        "state": anon.scrub(dev.get("state") or {}),
    }
    if dev.get("mode_capabilities") is not None:
        out["mode_capabilities"] = anon.scrub(dev["mode_capabilities"])
    return out


def _expiry(token: str | None) -> str | None:
    """ISO time of a token's expiry, 'no expiry claim' when it has none, None without a token."""
    if not token:
        return None
    exp = token_expiry(token)
    return datetime.fromtimestamp(exp, UTC).isoformat() if exp else "no expiry claim"
