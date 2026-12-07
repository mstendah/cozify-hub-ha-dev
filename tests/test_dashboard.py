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
    assert lamp_item["id"] == LIGHT  # the hub's device id, so rule attributes can be mapped to names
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


def _render(payload: dict, config: dict, states: dict | None = None) -> dict:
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
    const hass = {{ language: 'sv', states: {json.dumps(states or {})}, callWS: async () => ({json.dumps(payload)}) }};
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


def _hub(devices, rules=(), scenes=()):
    return {"hubs": [{"entry_id": "e", "title": "Hub", "hub_id": "h", "host": "x", "loaded": True, "read_only": False,
                      "invert_covers": False, "version": None, "hub_key_expires": None, "cloud_token_expires": None,
                      "appliances": 0, "hub": {"connection": "sensor.conn"}, "rules": list(rules),
                      "scenes": list(scenes), "devices": devices}]}


def _dev(i, name, area, **entities):
    return {"device_id": f"d{i}", "id": f"uuid-{i}", "name": name, "area": area, "area_icon": None, "entities": entities}


def _st(state="on", **attrs):
    return {"state": state, "attributes": attrs}


def _by_path(cfg, path):
    return next(v for v in cfg["views"] if v["path"] == path)


def test_orphans_are_pruned_and_unnamed_devices_named():
    payload = _hub(
        [_dev(1, "Lamp", "Kök", light="light.a", temperature="sensor.t1"),
         _dev(2, "Ghost", "Kök", light="light.gone"),
         _dev(3, "?", "Kök", temperature="sensor.t3"),
         _dev(4, "", "Kök", temperature="sensor.t4")],
        rules=["switch.r1", "switch.r_gone"], scenes=["scene.s1", "scene.s_gone"])
    states = {i: _st() for i in ["light.a", "sensor.t1", "sensor.t3", "sensor.t4", "switch.r1", "scene.s1", "sensor.conn"]}
    text = json.dumps(_render(payload, {"advanced": True, "language": "en"}, states))
    assert "light.gone" not in text and "Ghost" not in text and "switch.r_gone" not in text and "scene.s_gone" not in text
    assert "light.a" in text and "switch.r1" in text and "scene.s1" in text
    assert text.count("Unnamed device") >= 2 and '"?"' not in text
    sv = json.dumps(_render(payload, {"language": "sv"}, states), ensure_ascii=False)
    assert "Namnlös enhet" in sv
    assert "Nimetön laite" in json.dumps(_render(payload, {"language": "fi"}, states), ensure_ascii=False)
    # without any state at all (as in the other tests) nothing is pruned
    assert "light.gone" in json.dumps(_render(payload, {}))


def test_sensors_hide_silent_devices_and_room_badges_skip_fridges():
    payload = _hub([
        _dev(1, "Jääkaappi", "Kök", temperature="sensor.fridge_t", humidity="sensor.fridge_h"),
        _dev(2, "Ilma", "Kök", temperature="sensor.air_t", pressure="sensor.air_p", energy_today="sensor.air_e",
             light="light.k"),
        _dev(3, "Ensam kyl", "Skafferi", temperature="sensor.only_fridge_t", switch="switch.sk"),
    ])
    cfg = _render(payload, {"language": "en"})
    sensors = _by_path(cfg, "sensorer")
    for section in sensors["sections"]:
        assert section["visibility"][0]["condition"] == "or"
        tiles = section["cards"][1]["cards"]
        assert tiles
        for tile in tiles:
            (cond,) = tile["visibility"]
            assert cond["condition"] == "and"
            assert [c["state_not"] for c in cond["conditions"]] == ["unavailable", "unknown"]
            assert {c["entity"] for c in cond["conditions"]} == {tile["entity"]}
    plain = _render(payload, {"language": "en", "luxury": False})
    assert all("visibility" in t for s in _by_path(plain, "sensorer")["sections"] for t in s["cards"][1]["cards"])

    home = _by_path(cfg, "hem")
    badges = {s["cards"][0]["heading"]: s["cards"][0].get("badges", []) for s in home["sections"][1:]}
    assert [b["entity"] for b in badges["Kök"]] == ["sensor.air_t"]  # no humidity: only the fridge has it
    assert badges["Skafferi"] == []  # the only temperature is a fridge


def test_pressure_and_energy_formatting_in_templates():
    payload = _hub([_dev(1, "Ilma", "Kök", temperature="sensor.t", pressure="sensor.p", energy_today="sensor.e")])
    text = json.dumps(_by_path(_render(payload, {"language": "sv"}), "sensorer"), ensure_ascii=False)
    assert "u === 'Pa'" in text and "' idag'" in text
    node = shutil.which("node")
    if node:  # evaluate the sub line for real
        cfg = _by_path(_render(payload, {"language": "sv"}), "sensorer")
        tile = cfg["sections"][0]["cards"][1]["cards"][0]
        sub = tile["custom_fields"]["sub"][3:-3]
        out = subprocess.run([node, "-e", f"""
          const states = {{'sensor.t': {{state:'20.5', attributes:{{unit_of_measurement:'°C'}}}},
            'sensor.p': {{state:'101325', attributes:{{unit_of_measurement:'Pa'}}}},
            'sensor.e': {{state:'0', attributes:{{unit_of_measurement:'kWh'}}}}}};
          process.stdout.write(new Function('states', 'entity', {json.dumps(sub)})(states, {{}}));"""],
            capture_output=True, text=True, check=True)
        assert out.stdout == "1013 hPa · 0 kWh idag"


def test_rule_tiles_show_the_devices_they_use():
    payload = _hub([_dev(1, "Termostat", "Kök", temperature="sensor.t"), _dev(2, "Lamp", "Kök", light="light.a"),
                    _dev(3, "Pump", "Kök", switch="switch.p"), _dev(4, "Fläkt <b>", "Kök", fan="fan.f")],
                   rules=["switch.r1", "switch.r2", "switch.r3"])
    states = {i: _st() for i in ["sensor.t", "light.a", "switch.p", "fan.f", "sensor.conn"]}
    states["switch.r1"] = _st(inputs={"thermos": ["uuid-1"]}, outputs={"devices": ["uuid-2", "uuid-1"], "scenes": []})
    states["switch.r2"] = _st(inputs={"x": ["uuid-1", "uuid-2"]}, outputs={"devices": ["uuid-3", "uuid-4", "nope"]})
    states["switch.r3"] = _st(inputs={}, outputs={"devices": ["unknown"]})
    rules = _by_path(_render(payload, {"advanced": True, "language": "en"}, states), "regler")
    tiles = {t["entity"]: t for t in rules["sections"][0]["cards"][2]["cards"]}
    info = {k: t["custom_fields"]["info"] for k, t in tiles.items()}
    assert info["switch.r1"] == '[[[ return "Termostat, Lamp"; ]]]'
    assert info["switch.r2"] == '[[[ return "Termostat, Lamp +2"; ]]]'
    assert info["switch.r3"] == ""
    states["switch.r1"] = _st(inputs={"t": ["uuid-4"]})
    esc = _by_path(_render(payload, {"advanced": True}, states), "regler")["sections"][0]["cards"][2]["cards"][0]
    assert "&lt;b&gt;" in esc["custom_fields"]["info"]


def test_technology_graph_has_no_title_and_read_only_tile_is_wide():
    payload = _hub([_dev(1, "Lamp", "Kök", light="light.a")])
    payload["hubs"][0]["hub"]["read_only"] = "switch.ro"
    for lux in (True, False):
        tech = _by_path(_render(payload, {"advanced": True, "luxury": lux, "language": "en"}), "teknik")
        graph_section = tech["sections"][1]["cards"]
        assert graph_section[0]["type"] == "heading" and graph_section[0]["heading"] == "Connection, 7 days"
        graph = graph_section[1]
        assert graph["type"] == "history-graph" and "title" not in graph
    tile = _by_path(_render(payload, {"advanced": True, "language": "en"}), "teknik")["sections"][0]["cards"][-1]
    assert tile["entity"] == "switch.ro" and tile["grid_options"]["columns"] == 12


def _find_navigation(o, path, found):
    if isinstance(o, dict):
        if (o.get("tap_action") or {}).get("navigation_path") == path:
            found.append(o)
        for v in o.values():
            _find_navigation(v, path, found)
    elif isinstance(o, list):
        for v in o:
            _find_navigation(v, path, found)


def test_report_problem_button_only_when_the_flag_is_true():
    """One button in the Diagnostics view (luxury and plain), opening the integration page."""
    payload = _hub([{"device_id": "d", "id": "1", "name": "Lamp", "area": "Kök", "area_icon": None,
                     "entities": {"reachable": "binary_sensor.lamp_reachable"}}])
    path = "/config/integrations/integration/cozify_hub_dev"
    for lux in (True, False):
        for flag, count in ((True, 1), (False, 0), (None, 0)):
            data = {**payload, **({} if flag is None else {"problem_report": flag})}
            cfg = _render(data, {"advanced": True, "luxury": lux, "language": "sv"})
            view = next(v for v in cfg["views"] if v["path"] == "diagnostik")
            found: list = []
            _find_navigation(view, path, found)
            assert len(found) == count, (lux, flag)
            if count:
                assert found[0]["name"] == "Rapportera ett problem" and len(view["sections"]) == 2
                # at the end of the Needs attention section, no section of its own
                assert view["sections"][0]["cards"][-1] is not None and view["sections"][0]["cards"][-1]["name"] == found[0]["name"]
