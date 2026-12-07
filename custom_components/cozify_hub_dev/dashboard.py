"""A ready-made dashboard: a strategy served by the integration itself.

The JavaScript strategy (frontend/cozify-hub-dev-strategy.js) is loaded on every
page, so from Home Assistant 2026.5 "Cozify Hub (dev)" is offered in the new
dashboard dialog under Community dashboards. On older versions it can be used
with `strategy: {type: custom:cozify-hub-dev}`.

The strategy asks this websocket command which entities belong to which hub
device and what they are, so it works whatever the entities or devices have been
renamed to, and it groups devices by their Home Assistant area.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.loader import async_get_integration

from . import report
from .api import token_expiry
from .const import CONF_HOST, CONF_HUB_ID, CONF_INVERT_COVERS, CONF_READ_ONLY, DOMAIN

URL_BASE = f"/{DOMAIN}"
JS_FILE = "cozify-hub-dev-strategy.js"
WS_TYPE = f"{DOMAIN}/dashboard"
_DONE = f"{DOMAIN}_dashboard_ready"
HUB_KEYS = {"connection", "access_mode", "version", "spec_revision", "read_only"}


async def async_setup_dashboard(hass: HomeAssistant) -> None:
    """Serve the strategy and register the websocket command, once."""
    if hass.data.get(_DONE):
        return
    hass.data[_DONE] = True
    websocket_api.async_register_command(hass, ws_dashboard)
    if "frontend" not in hass.config.components or getattr(hass, "http", None) is None:
        return  # no user interface (tests, or a headless install)
    from homeassistant.components.frontend import add_extra_js_url
    from homeassistant.components.http import StaticPathConfig

    integration = await async_get_integration(hass, DOMAIN)
    folder = Path(__file__).parent / "frontend"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(URL_BASE, str(folder), cache_headers=False)])
    # The URL carries the version and a hash of the file, so browsers and caching proxies in front of
    # Home Assistant (Cloudflare caches .js for hours) fetch the new file after every change.
    digest = await hass.async_add_executor_job(_file_hash, folder / JS_FILE)
    add_extra_js_url(hass, f"{URL_BASE}/{JS_FILE}?v={integration.version}-{digest}")


def _file_hash(path: Path) -> str:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()[:10]
    except OSError:
        return "0"


def _expires(token: str | None) -> int | None:
    exp = token_expiry(token or "")
    return int(exp) if exp else None


def hubs(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Each hub with its devices (by area) and its hub-level entities, keyed by role."""
    ereg = er.async_get(hass)
    dreg = dr.async_get(hass)
    areas = ar.async_get(hass)
    out = []
    for entry in hass.config_entries.async_entries(DOMAIN):
        hub_id = entry.data.get(CONF_HUB_ID, "")
        prefix = f"{hub_id}_"
        hub: dict[str, str] = {}
        rules: list[str] = []
        scenes: list[str] = []
        devices: dict[str, dict[str, Any]] = {}
        for ent in er.async_entries_for_config_entry(ereg, entry.entry_id):
            uid = ent.unique_id or ""
            if ent.disabled_by is not None or not uid.startswith(prefix):
                continue
            rest = uid[len(prefix):]
            if rest in HUB_KEYS:
                hub[rest] = ent.entity_id
                continue
            if rest.startswith(("rule_", "rule_state_")):
                rules.append(ent.entity_id)
                continue
            if rest.startswith("scene_"):
                scenes.append(ent.entity_id)
                continue
            device = dreg.async_get(ent.device_id) if ent.device_id else None
            if device is None:
                continue
            dev_id = next((i[len(prefix):] for d, i in device.identifiers if d == DOMAIN and i.startswith(prefix)), None)
            if not dev_id or not rest.startswith(f"{dev_id}_"):
                continue
            key = rest[len(dev_id) + 1:]
            area_id = ent.area_id or device.area_id
            area = areas.async_get_area(area_id) if area_id else None
            item = devices.setdefault(device.id, {
                "device_id": device.id,
                "id": dev_id,
                "name": device.name_by_user or device.name or dev_id,
                "area": area.name if area else None,
                "area_icon": area.icon if area else None,
                "entities": {},
            })
            if ent.area_id and area and item["area"] is None:
                item["area"], item["area_icon"] = area.name, area.icon
            item["entities"][key] = ent.entity_id

        coordinator = getattr(entry, "runtime_data", None) if entry.state is ConfigEntryState.LOADED else None
        client = getattr(coordinator, "client", None)
        out.append({
            "entry_id": entry.entry_id,
            "title": entry.title,
            "hub_id": hub_id,
            "host": entry.options.get(CONF_HOST) or entry.data.get(CONF_HOST),
            "loaded": coordinator is not None,
            "read_only": bool(entry.options.get(CONF_READ_ONLY, entry.data.get(CONF_READ_ONLY, False))),
            "invert_covers": bool(entry.options.get(CONF_INVERT_COVERS, False)),
            "version": getattr(client, "version", None),
            "hub_key_expires": _expires(getattr(client, "hub_key", None)),
            "cloud_token_expires": _expires(getattr(client, "cloud_token", None)),
            "appliances": len(getattr(getattr(coordinator, "appliances", None), "device_ids", ()) or ()),
            "hub": hub,
            "rules": sorted(rules),
            "scenes": sorted(scenes),
            "devices": sorted(devices.values(), key=lambda d: ((d["area"] or "~").casefold(), d["name"].casefold())),
        })
    return out


@callback
@websocket_api.websocket_command({vol.Required("type"): WS_TYPE})
def ws_dashboard(hass, connection, msg) -> None:
    # problem_report: whether the Diagnostics view offers the button that opens the integration page
    connection.send_result(msg["id"], {"hubs": hubs(hass), "problem_report": bool(report.PROBLEM_REPORT)})
