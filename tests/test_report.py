"""Problem report (shared standard, version 1): mail, block, file, size ladder, privacy, options flow, log."""
from __future__ import annotations

import json
import logging
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.update_coordinator import UpdateFailed
from homeassistant.setup import async_setup_component

from custom_components.cozify_hub_dev import beta, report
from custom_components.cozify_hub_dev.const import DOMAIN

from .conftest import HUB_ID

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "decode_report.py"
PKG = ROOT / "custom_components" / DOMAIN
MANIFEST_VERSION = json.loads((PKG / "manifest.json").read_text())["version"]

TOKEN = "eyJhbGciOiJIUzI1NiJ9.eyJleHAiOjQ3MDAwMDAwMDB9.c2lnbmF0dXJlLXNlY3JldA"
HUBKEY = "eyJhbGciOiJIUzI1NiJ9.eyJleHAiOjQ3MDAwMDAwMDB9.aHVia2V5LXNlY3JldC1zaWc"
MAC = "f8:dc:7a:12:34:56"
HOST = "192.0.2.10"
EMAIL = "a@example.com"


async def _ready(hass, entry, setup):
    assert await async_setup_component(hass, "http", {})
    c = entry.runtime_data
    c.client.cloud_token, c.client.hub_key = TOKEN, HUBKEY
    return c


def _private(entry):
    c = entry.runtime_data
    found = {HUB_ID, HOST, EMAIL, TOKEN, HUBKEY, MAC, entry.entry_id, *c.devices, *c.rooms, *c.rules, *c.scenes}
    found |= {r["name"] for r in c.rooms.values()}
    from homeassistant.helpers import entity_registry as er
    found |= {e.entity_id for e in er.async_entries_for_config_entry(er.async_get(c.hass), entry.entry_id)}
    return found


def _body(made):
    return parse_qs(urlparse(made["mailto"]).query)["body"][0]


async def test_subject_body_and_privacy(hass, hass_client, entry, setup):
    c = await _ready(hass, entry, setup)
    dev = next(iter(c.devices))
    c.devices[dev]["state"].update({"ip": HOST, "macAddress": MAC, "note": f"{MAC} {HOST} {EMAIL} Office",
                                    "link": "switch.test_hub_rule_coffee_watcher"})
    logging.getLogger(f"custom_components.{DOMAIN}.coordinator").warning(
        "bad %s %s %s %s %s %s", MAC, HOST, EMAIL, TOKEN, HUB_ID, "switch.test_hub_rule_coffee_watcher")
    made = await report.async_build(hass, entry, "devices", "day", "The lamp is wrong. Mail me at kalle@example.com", True)
    assert made["subject"] == f"Cozify HUB HomeAssistant: devices ({MANIFEST_VERSION})"
    assert made["mailto"].startswith("mailto:support@cozify.fi?") and made["fits"]
    q = parse_qs(urlparse(made["mailto"]).query)
    assert q["subject"] == [made["subject"]]
    lines = _body(made).split("\n")
    assert lines[0].startswith(f"Cozify Hub (dev) {MANIFEST_VERSION} · Home Assistant ")
    assert lines[1:5] == ["Problem: devices", "When: within the last 24 hours", "",
                          "What happened:"]
    assert lines[5] == "The lamp is wrong. Mail me at kalle@example.com"      # the user's words, unchanged
    assert lines[7] == report.KEEP_TEXT and lines[9] == report.BEGIN and lines[-2] == report.END
    got = report.decode(_body(made))
    assert (got["schema"], got["product"], got["kind"]) == (1, "hub", "problem")
    assert got["integration"] == {"domain": DOMAIN, "name": "Cozify Hub (dev)", "version": MANIFEST_VERSION}
    assert set(got["ha"]) == {"version", "language", "time_zone", "currency"}
    assert got["report"]["area"] == "devices" and got["report"]["names"] is True
    assert "kalle@example.com" not in json.dumps(got)
    whole = json.dumps(got, ensure_ascii=False) + _body(made).split(report.BEGIN)[0].replace("kalle@example.com", "")
    for secret in _private(entry):
        assert secret not in whole, secret
    names = {d["name"] for d in got["data"]["devices"]}
    assert "Desk lamp" in names and {r["name"] for r in got["data"]["rules"]} == {"Coffee watcher"}
    assert any("bad" in ln and "<mac>" in ln for ln in got["data"]["log"])
    assert set(got["data"]) == {
        "loaded", "hub_firmware", "connection", "access", "counts", "hub_key_days_left", "cloud_token_days_left",
        "invert_covers", "options", "last_poll_seconds_ago", "last_poll_error", "issues", "log", "devices_included",
        "devices", "rules", "scenes"}
    assert got["data"]["options"] == {} and got["data"]["counts"]["rooms"] == 1
    assert got["data"]["last_poll_seconds_ago"] is not None and got["data"]["hub_key_days_left"] > 1000


async def test_names_off_numbers_everything(hass, entry, setup):
    c = await _ready(hass, entry, setup)
    made = await report.async_build(hass, entry, "rules", "hour", "x", False)
    whole = json.dumps(report.decode(_body(made)), ensure_ascii=False)
    models = {d.get("model") for d in c.devices.values()}      # a model is not a name the user gave
    for name in ([d["name"] for d in c.devices.values()] + [s["name"] for s in c.scenes.values()]
                 + [r["config"]["name"] for r in c.rules.values()] + ["Office"]):
        if name in models:
            continue
        assert name not in whole, name
    data = report.decode(_body(made))["data"]
    assert [d["name"] for d in data["devices"]] == [f"device {n}" for n in range(1, len(c.devices) + 1)]
    assert data["rules"][0]["name"] == "rule 1" and data["scenes"][0]["name"] == "scene 1"
    first = sorted(c.devices)[0]
    assert data["devices"][0]["type"] == c.devices[first]["type"]       # numbered by sorted hub id


async def test_labels_are_english_in_swedish(hass, entry, setup):
    hass.config.language = "sv"
    made = await report.async_build(hass, entry, "connection", "week", "Det fungerar inte", True)
    body = _body(made)
    assert "Problem: connection\nWhen: within the last week\n\nWhat happened:\nDet fungerar inte\n" in body
    assert body.split("\n")[0].endswith(" · sv") and report.decode(body)["ha"]["language"] == "sv"


async def test_state_of_hub_in_data(hass, entry, setup):
    c = entry.runtime_data
    c.last_update_success, c.last_exception = False, UpdateFailed("cannot reach 10.9.8.7")
    ir.async_create_issue(hass, DOMAIN, "x", is_fixable=False, severity=ir.IssueSeverity.WARNING, translation_key="some_key")
    data = report.decode(_body(await report.async_build(hass, entry, "other", "day", "", True)))["data"]
    assert data["last_poll_error"] == "cannot reach <ip>" and "some_key" in data["issues"]
    assert data["connection"] in ("local", "cloud") and data["access"] == "full" and data["loaded"] is True
    d = next(x for x in data["devices"] if x["name"] == "Air quality sensor")
    assert d["reachable"] is True and d["last_seen"].endswith("+00:00") and d["state"]["co2Ppm"] == 470
    assert {"name", "type", "manufacturer", "model", "capabilities", "reachable", "last_seen", "state"} == set(d)


async def test_size_ladder_each_rung(hass, entry, setup, monkeypatch):
    c = entry.runtime_data
    for n in range(60):                                   # many unreachable-able devices with bulky state
        c.devices[f"d{n:03}"] = {"name": f"Lamp {n}", "type": "LIGHT", "manufacturer": "X", "model": "M",
                                 "capabilities": {"values": ["DEVICE"]},
                                 "state": {"reachable": n % 20 != 0, "lastSeen": 1793914039897,
                                           "blob": [(n * 7919 + i * 104729) % 100003 for i in range(40)]}}
    lights = sum(1 for d in c.devices.values() if d.get("type") == "LIGHT")
    first = await report.async_build(hass, entry, "devices", "day", "t", True)
    sizes = first["sizes"]
    assert len(sizes) == 4 and sizes == sorted(sizes, reverse=True) and len(set(sizes)) == 4
    for i, rung in enumerate(report.RUNGS):
        monkeypatch.setattr(report, "MAILTO_MAX", sizes[i])
        made = await report.async_build(hass, entry, "devices", "day", "t", True)
        assert made["fits"] and made["rung"] == rung and len(made["mailto"]) <= sizes[i]
        data = report.decode(_body(made))["data"]
        assert data["devices_included"] == report.DEVICES_INCLUDED[rung]
        if rung == "full":
            assert "state" in data["devices"][0]
        elif rung == "without_state":
            assert len(data["devices"]) == len(c.devices) and "state" not in data["devices"][0]
        elif rung == "unreachable_only":
            assert data["devices"] and all(not d["reachable"] for d in data["devices"])
            assert data["device_types"]["LIGHT"] == lights
        else:
            assert "devices" not in data and "device_types" not in data and data["counts"]["devices"] == len(c.devices)
    monkeypatch.setattr(report, "MAILTO_MAX", sizes[3] - 1)
    made = await report.async_build(hass, entry, "devices", "day", "t", True)
    assert not made["fits"] and made["rung"] == "none" and report.BEGIN not in made["body"]
    assert report.NO_FIT_TEXT in made["body"]
    assert made["report"]["data"]["devices_included"] == "all"            # the file keeps everything


async def test_file_view_and_expiry(hass, hass_client, entry, setup):
    await _ready(hass, entry, setup)
    made = await report.async_build(hass, entry, "other", "day", "hello", True)
    assert "authSig=" in made["file_url"]
    client = await hass_client()
    resp = await client.get(made["file_url"])
    assert resp.status == 200 and "attachment" in resp.headers["Content-Disposition"]
    text = await resp.text()
    assert text.startswith(f"Subject: Cozify HUB HomeAssistant: other ({MANIFEST_VERSION})\nTo: support@cozify.fi\n\n")
    assert report.decode(text)["report"]["area"] == "other"
    assert (await client.get(f"/api/{DOMAIN}/report/nope")).status == 404
    files = hass.data[f"{DOMAIN}_report"]["files"]
    for token, (_, name, body) in list(files.items()):
        files[token] = (0.0, name, body)                                  # expired
    assert (await client.get(made["file_url"])).status == 404


def test_tool_round_trip_quoted_crlf(tmp_path):
    block = report.encode({"schema": 1, "product": "hub", "kind": "problem", "report": {"text": "x"},
                           "data": {"n": list(range(300))}})
    mail = "Hej\r\n> What happened:\r\n" + "".join(f"> {ln}\r\n" for ln in block.split("\n")) + "Mvh\r\n"
    src = tmp_path / "m.eml"
    src.write_text(mail, encoding="utf-8", newline="")
    out = subprocess.run([sys.executable, "-I", str(TOOL), str(src)], capture_output=True, text=True, check=True)
    assert json.loads(out.stdout)["data"]["n"][-1] == 299


async def test_problem_report_round_trip_through_tool(hass, entry, setup, tmp_path):
    made = await report.async_build(hass, entry, "values", "day", "åäö", True)
    f = tmp_path / "file.txt"
    f.write_text(f"Subject: {made['subject']}\nTo: support@cozify.fi\n\n{made['body']}", encoding="utf-8")
    out = subprocess.run([sys.executable, "-I", str(TOOL), str(f)], capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == made["report"]
    quoted = tmp_path / "q.eml"
    quoted.write_text("".join(f"> {ln}\r\n" for ln in made["body"].split("\n")), encoding="utf-8", newline="")
    out = subprocess.run([sys.executable, "-I", str(TOOL), str(quoted)], capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == made["report"]


async def test_log_capture_is_capped_at_40(hass, entry, setup):
    log = logging.getLogger(f"custom_components.{DOMAIN}.api")
    for n in range(55):
        log.warning("problem number %d", n)
    log.error("last one")
    log.info("not kept")
    data = report.decode(_body(await report.async_build(hass, entry, "other", "day", "", True)))["data"]
    assert len(data["log"]) == 40 and data["log"][-1].endswith("ERROR api: last one")
    assert "problem number 16" in data["log"][0] and not any("not kept" in ln for ln in data["log"])


async def test_options_flow_report_end_to_end(hass, entry, setup):
    await _ready(hass, entry, setup)
    coordinator, options = entry.runtime_data, dict(entry.options)
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    assert flow["type"] is FlowResultType.MENU and flow["menu_options"] == ["settings", "report_problem"]
    step = await hass.config_entries.options.async_configure(flow["flow_id"], {"next_step_id": "report_problem"})
    assert step["step_id"] == "report_problem"
    step = await hass.config_entries.options.async_configure(step["flow_id"], {
        "report_area": "scenes", "report_when": "hour", "report_text": "Scene does nothing", "report_names": True})
    assert step["step_id"] == "report_fits"
    ph = step["description_placeholders"]
    assert ph["mailto"].startswith("mailto:support@cozify.fi?subject=Cozify%20HUB%20HomeAssistant%3A%20scenes")
    assert "authSig=" in ph["file"] and ph["address"] == "support@cozify.fi" and ph["subject"].startswith("Cozify HUB")
    done = await hass.config_entries.options.async_configure(step["flow_id"], {})
    await hass.async_block_till_done()
    assert done["type"] is FlowResultType.CREATE_ENTRY and dict(entry.options) == options
    assert entry.runtime_data is coordinator                               # nothing was reloaded


async def test_too_long_goes_as_file_in_the_flow(hass, entry, setup):
    await _ready(hass, entry, setup)
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    step = await hass.config_entries.options.async_configure(flow["flow_id"], {"next_step_id": "report_problem"})
    step = await hass.config_entries.options.async_configure(step["flow_id"], {
        "report_area": "other", "report_when": "day", "report_text": "lång text " * 900, "report_names": True})
    assert step["step_id"] == "report_file"


async def test_settings_path_is_unchanged(hass, entry, setup):
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    step = await hass.config_entries.options.async_configure(flow["flow_id"], {"next_step_id": "settings"})
    assert step["step_id"] == "settings"
    assert {"host", "prefer_local", "read_only"} <= {str(k) for k in step["data_schema"].schema}


async def test_switch_off_hides_menu_and_flag(hass, entry, setup, hass_ws_client, monkeypatch):
    monkeypatch.setattr(report, "PROBLEM_REPORT", False)
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    assert flow["menu_options"] == ["settings"]
    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": f"{DOMAIN}/dashboard"})
    assert (await client.receive_json())["result"]["problem_report"] is False


async def test_problem_report_is_independent_of_the_beta_switch(hass, entry, fake_hub, hass_client, hass_ws_client,
                                                                monkeypatch):
    monkeypatch.setattr(beta, "BETA_PROGRAM", False)
    assert report.PROBLEM_REPORT is True
    assert await async_setup_component(hass, "http", {})
    assert await async_setup_component(hass, DOMAIN, {})   # sets up the entry too; before the web server starts
    await hass.async_block_till_done()
    assert entry.state.name == "LOADED"
    client = await hass_ws_client(hass)
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    assert flow["menu_options"] == ["settings", "report_problem"]
    step = await hass.config_entries.options.async_configure(flow["flow_id"], {"next_step_id": "report_problem"})
    step = await hass.config_entries.options.async_configure(step["flow_id"], {"report_area": "other", "report_when": "day"})
    resp = await (await hass_client()).get(step["description_placeholders"]["file"])
    assert resp.status == 200 and report.decode(await resp.text())["kind"] == "problem"
    await client.send_json({"id": 1, "type": f"{DOMAIN}/dashboard"})
    assert (await client.receive_json())["result"]["problem_report"] is True


async def test_unloaded_hub_still_reports(hass, entry):
    from homeassistant.loader import async_get_integration

    await async_get_integration(hass, DOMAIN)
    made = await report.async_build(hass, entry, "connection", "day", "never connects", True)
    data = report.decode(_body(made))["data"]
    assert data["loaded"] is False and data["connection"] is None and data["counts"]["devices"] == 0
    assert data["options"] == {}


def test_texts_no_apostrophes_and_every_language_has_the_steps():
    for name in ("strings.json", "translations/en.json", "translations/sv.json", "translations/fi.json"):
        d = json.loads((PKG / name).read_text(encoding="utf-8"))
        steps = d["options"]["step"]
        for key in ("init", "report_problem", "report_fits", "report_file"):
            assert "'" not in json.dumps(steps[key], ensure_ascii=False), (name, key)
        assert set(steps["init"]["menu_options"]) == {"settings", "report_problem"}
        assert set(d["selector"]["report_area"]["options"]) == set(report.AREAS)
        assert set(d["selector"]["report_when"]["options"]) == set(report.WHENS)
        for key in ("report_fits", "report_file"):
            for ph in ("{mailto}", "{file}", "{address}", "{subject}"):
                assert ph in steps[key]["description"], (name, key, ph)


def test_short_room_names_are_scrubbed_as_whole_words():
    from types import SimpleNamespace

    from custom_components.cozify_hub_dev.diagnostics import Anonymizer

    c = SimpleNamespace(
        devices={}, scenes={}, rules={}, client=SimpleNamespace(name=None),
        rooms={"r1": {"name": "Hall"}, "r2": {"name": "Kök"}, "r3": {"name": "WC"}},
    )
    anon = Anonymizer(c)
    assert anon.scrub("Lamp in Hall, kök and WC") == "Lamp in [name], [name] and WC"
    assert anon.scrub({"mode": "heat", "note": "Hallway"}) == {"mode": "heat", "note": "Hallway"}
