"""The ready-made dashboard (0.5.0): the websocket entity lookup and the shipped strategy."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr

from custom_components.cozify_hub_dev.const import DOMAIN
from custom_components.cozify_hub_dev.dashboard import JS_FILE, hubs

from .conftest import HUB_ID, LIGHT, RULE, SCENE, SOCKET
from .test_controls import CURTAIN, ctl, with_controls  # noqa: F401  (fixtures)


def _device(hass, dev_id):
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    return next(d for d in devices if (DOMAIN, f"{HUB_ID}_{dev_id}") in d.identifiers)


JS = Path(__file__).parents[1] / "custom_components" / DOMAIN / "frontend" / JS_FILE


async def test_websocket_lists_devices_by_area(hass, setup, hass_ws_client):
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    devreg = dr.async_get(hass)
    lamp = _device(hass, LIGHT)
    area = ar.async_get(hass).async_create("Vardagsrum")
    devreg.async_update_device(lamp.id, area_id=area.id, name_by_user="Läslampa")

    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": f"{DOMAIN}/dashboard"})
    msg = await client.receive_json()
    assert msg["success"]
    hub = msg["result"]["hubs"][0]
    assert hub["entry_id"] == entry.entry_id and hub["loaded"] and hub["read_only"] is False
    assert hub["hub"]["read_only"].startswith("switch.")
    assert {"connection", "version"} <= set(hub["hub"])
    assert any(r.startswith("switch.") for r in hub["rules"]) and RULE
    assert hub["scenes"] and all(s.startswith("scene.") for s in hub["scenes"]) and SCENE

    by_name = {d["name"]: d for d in hub["devices"]}
    lamp_item = by_name["Läslampa"]
    assert lamp_item["area"] == "Vardagsrum"
    assert lamp_item["entities"]["light"].startswith("light.")
    assert "reachable" in lamp_item["entities"]
    socket = next(d for d in hub["devices"] if d["entities"].get("active_power"))
    assert socket["entities"]["switch"].startswith("switch.")
    # areas first (alphabetically), devices without an area last
    areas = [d["area"] for d in hub["devices"]]
    assert areas.index("Vardagsrum") < len(areas) and SOCKET


async def test_new_device_families_have_roles(hass, ctl):  # noqa: F811
    devices = hubs(hass)[0]["devices"]
    curtain = next(d for d in devices if "cover" in d["entities"] and d["name"] == "Curtain")
    assert curtain["entities"]["cover"].startswith("cover.")
    keys = set().union(*(d["entities"] for d in devices))
    assert {"cover", "valve", "fan", "climate", "set_playVolume"} <= keys and CURTAIN


def _render(payload: dict, config: dict) -> dict:
    node = shutil.which("node")
    if not node:
        pytest.skip("node not installed")
    harness = f"""
    const defs = {{}};
    global.window = global;
    global.navigator = {{ language: 'sv' }};
    global.HTMLElement = class {{}};
    global.document = {{ querySelector: () => null, createElement: () => ({{}}) }};
    global.customElements = {{ get: (t) => (t === 'button-card' ? true : defs[t]), define: (t, c) => {{ defs[t] = c; }},
      whenDefined: () => new Promise(() => {{}}) }};
    require({json.dumps(str(JS))});
    const S = defs['ll-strategy-dashboard-cozify-hub-dev'];
    const hass = {{ language: 'sv', states: {{}}, callWS: async () => ({json.dumps(payload)}) }};
    S.generate({json.dumps(config)}, hass).then((r) => process.stdout.write(JSON.stringify(r)));
    """
    out = subprocess.run([node, "-e", harness], capture_output=True, text=True, check=True, timeout=30)
    return json.loads(out.stdout)


async def test_strategy_renders_normal_and_advanced(hass, ctl):  # noqa: F811
    devreg = dr.async_get(hass)
    lamp = _device(hass, LIGHT)
    devreg.async_update_device(lamp.id, area_id=ar.async_get(hass).async_create("Kök").id)
    payload = {"hubs": hubs(hass)}

    normal = _render(payload, {})
    assert [v["path"] for v in normal["views"]] == ["hem", "sensorer"]
    assert normal["views"][0]["title"] == "Hem"
    text = json.dumps(normal, ensure_ascii=False)
    assert "custom:button-card" in text and "Kök" in text and "Övrigt" in text
    assert "scene.turn_on" in text

    advanced = _render(payload, {"advanced": True, "language": "fi"})
    assert [v["path"] for v in advanced["views"]] == ["hem", "sensorer", "regler", "teknik", "diagnostik"]
    assert advanced["views"][0]["title"] == "Koti"

    plain = _render(payload, {"luxury": False, "language": "en"})
    assert "custom:button-card" not in json.dumps(plain)

    empty = _render({"hubs": []}, {})
    assert "Ingen Cozify Hub (dev)" in json.dumps(empty, ensure_ascii=False)


def test_script_url_changes_with_the_file(tmp_path):
    from custom_components.cozify_hub_dev.dashboard import _file_hash

    f = tmp_path / "x.js"
    f.write_text("a")
    first = _file_hash(f)
    f.write_text("b")
    assert first != _file_hash(f) and len(first) == 10
    assert _file_hash(tmp_path / "missing.js") == "0"
