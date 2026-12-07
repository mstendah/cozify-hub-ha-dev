"""Problem report (shared standard, version 3): readable mail, file with the complete JSON, length, privacy, options flow."""
from __future__ import annotations

import importlib.util
import json
import logging
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.update_coordinator import UpdateFailed
from homeassistant.setup import async_setup_component

from custom_components.cozify_hub_dev import report
from custom_components.cozify_hub_dev.const import DOMAIN

from .conftest import HUB_ID
from .test_controls import AIRCON, CURTAIN, EXTRA

pytest_plugins = ["tests.test_controls"]       # the hub with curtains, valves and air conditioners (fixture ctl)

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "decode_report.py"
PKG = ROOT / "custom_components" / DOMAIN
MANIFEST_VERSION = json.loads((PKG / "manifest.json").read_text())["version"]

TOKEN = "eyJhbGciOiJIUzI1NiJ9.eyJleHAiOjQ3MDAwMDAwMDB9.c2lnbmF0dXJlLXNlY3JldA"
HUBKEY = "eyJhbGciOiJIUzI1NiJ9.eyJleHAiOjQ3MDAwMDAwMDB9.aHVia2V5LXNlY3JldC1zaWc"
MAC = "f8:dc:7a:12:34:56"
HOST = "192.0.2.10"
EMAIL = "a@example.com"
ENTITY = "switch.test_hub_rule_coffee_watcher"
BASE64_RUN = re.compile(r"[A-Za-z0-9+/=]{60,}")


def _tool():
    spec = importlib.util.spec_from_file_location("decode_report", TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _run_tool(path, *args):
    return subprocess.run([sys.executable, "-I", str(TOOL), str(path), *args], capture_output=True, text=True, check=True)


async def _ready(hass, entry, setup):
    assert await async_setup_component(hass, "http", {})
    c = entry.runtime_data
    c.client.cloud_token, c.client.hub_key = TOKEN, HUBKEY
    return c


def _private(entry):
    c = entry.runtime_data
    found = {HOST, EMAIL, TOKEN, HUBKEY, MAC, ENTITY, entry.entry_id, *c.devices, *c.rooms, *c.rules, *c.scenes}
    found |= {r["name"] for r in c.rooms.values()}
    found |= {e.entity_id for e in er.async_entries_for_config_entry(er.async_get(c.hass), entry.entry_id)}
    return found


def _without_hub_id(text):
    """The hub id is in the mail on purpose (version line and data line) and in the file's JSON; nowhere else."""
    assert HUB_ID in text
    return (text.replace(f" · Hub ID {HUB_ID}", "").replace(f"Hub ID: {HUB_ID}", "")
            .replace(f'"hub_id": "{HUB_ID}"', ""))


def _body(made):
    return parse_qs(urlparse(made["mailto"]).query)["body"][0]


def _lines(made):
    return _body(made).split("\n")


def _section(lines, header):
    """The indented lines under a header line."""
    at = lines.index(header)
    out = []
    for line in lines[at + 1:]:
        if not line.startswith("  "):
            break
        out.append(line.strip())
    return out


def _no_packed_data(text):
    assert "BEGIN" not in text and "-----END" not in text and not BASE64_RUN.search(text)


async def test_mail_format_order_and_privacy(hass, hass_client, entry, setup):
    c = await _ready(hass, entry, setup)
    dev = next(iter(c.devices))
    c.devices[dev]["state"].update({"ip": HOST, "macAddress": MAC, "note": f"{MAC} {HOST} {EMAIL} Office",
                                    "link": ENTITY})
    logging.getLogger(f"custom_components.{DOMAIN}.coordinator").warning(
        "bad %s %s %s %s %s %s", MAC, HOST, EMAIL, TOKEN, HUB_ID, ENTITY)
    words = "The lamp is wrong, åäö.\n  Second line: with   spaces\nMail me at kalle@example.com"
    made = await report.async_build(hass, entry, "devices", "day", words, True)
    assert made["subject"] == f"Cozify HUB HomeAssistant: devices ({MANIFEST_VERSION})"
    assert made["mailto"].startswith("mailto:support@cozify.fi?") and made["fits"] and made["left_out"] == {}
    assert parse_qs(urlparse(made["mailto"]).query)["subject"] == [made["subject"]]
    lines = _lines(made)
    assert lines[0].startswith(f"Cozify Hub (dev) {MANIFEST_VERSION} · Home Assistant ")
    assert lines[0].endswith(f" · Hub ID {HUB_ID}")
    assert lines[1:5] == ["Problem: devices", "When: within the last 24 hours", "", "What happened:"]
    assert lines[5:8] == words.split("\n")                                  # the user's words, unchanged
    assert lines[8:10] == ["", "Data the integration collected:"]
    labels = [ln.split(":")[0] for ln in lines[10:] if ln and not ln.startswith(" ")]
    assert labels == [
        "Hub ID", "Hub firmware", "Connection", "Access", "Last poll", "Last poll error", "Hub key days left",
        "Cloud token days left", "Counts", "Options", "Open issues", "Devices that do not answer",
        "Warnings and errors (newest first)", "Devices", "Rules", "Scenes"]
    body = _body(made)
    assert "Hub firmware: 1.14.12.20\nConnection: " in body and "Access: full\n" in body
    assert f"Counts: devices {len(c.devices)}, rules 1, scenes 1, rooms 1\n" in body and "Options: invert_covers=false\n" in body
    assert "Rules:\n  Coffee watcher (" in body and "Scenes:\n  Evening\n" in body
    assert any(ln.startswith("  Desk lamp (") for ln in _section(lines, "Devices:")) or "  Desk lamp (" in body
    log = _section(lines, "Warnings and errors (newest first):")
    assert len(log) == 1 and "<mac>" in log[0] and "bad" in log[0]
    # No packed data anywhere, and nothing private anywhere in the mail or the file.
    file_text = made["file_text"]
    for text in (body, file_text):
        _no_packed_data(text)
    for secret in _private(entry):
        assert secret not in body.replace("kalle@example.com", ""), secret
        assert secret not in file_text.replace("kalle@example.com", ""), secret
    assert "kalle@example.com" not in json.dumps(made["report"])               # scrubbed in the data
    got = made["report"]
    assert (got["schema"], got["product"], got["kind"]) == (3, "hub", "problem")
    assert got["integration"] == {"domain": DOMAIN, "name": "Cozify Hub (dev)", "version": MANIFEST_VERSION}
    assert set(got["ha"]) == {"version", "language", "time_zone", "currency"}
    assert got["report"]["area"] == "devices" and got["report"]["names"] is True
    assert {d["name"] for d in got["data"]["devices"]} >= {"Desk lamp"}
    assert set(got["data"]) == {
        "loaded", "hub_id", "hub_firmware", "connection", "access", "counts", "hub_key_days_left", "cloud_token_days_left",
        "invert_covers", "options", "last_poll_seconds_ago", "last_poll_error", "issues", "log",
        "devices", "rules", "scenes"}
    assert got["data"]["hub_id"] == HUB_ID
    assert got["data"]["options"] == {} and got["data"]["counts"]["rooms"] == 1
    assert got["data"]["last_poll_seconds_ago"] is not None and got["data"]["hub_key_days_left"] > 1000


async def test_names_off_numbers_everything(hass, entry, setup):
    c = await _ready(hass, entry, setup)
    made = await report.async_build(hass, entry, "devices", "hour", "x", False)
    whole = _body(made) + made["file_text"]
    models = {d.get("model") for d in c.devices.values()}      # a model is not a name the user gave
    for name in ([d["name"] for d in c.devices.values()] + [s["name"] for s in c.scenes.values()]
                 + [r["config"]["name"] for r in c.rules.values()] + ["Office"]):
        if name in models:
            continue
        assert name not in whole, name
    data = made["report"]["data"]
    assert [d["name"] for d in data["devices"]] == [f"device {n}" for n in range(1, len(c.devices) + 1)]
    assert data["rules"][0]["name"] == "rule 1" and data["scenes"][0]["name"] == "scene 1"
    assert "  rule 1 (" in _body(made) and "  scene 1\n" in _body(made)
    first = sorted(c.devices)[0]
    assert data["devices"][0]["type"] == c.devices[first]["type"]       # numbered by sorted hub id


async def test_known_private_values_never_appear(hass, entry, setup):
    """A hub with private values everywhere: none of them is in the mail or the file, names on or off."""
    c = await _ready(hass, entry, setup)
    c.rooms.update({"room-sauna-id": {"name": "Sauna deluxe"}, "room-hall-id": {"name": "Hall"}})
    for n, dev in enumerate(c.devices.values()):
        dev["name"] = dev["name"].replace("Hall thermostat", "Downstairs thermostat")   # a device named after a room
        dev["state"]["note"] = f"in Sauna deluxe and Hall, {MAC}, {HOST}, {EMAIL}, {ENTITY}, {HUB_ID}"
        dev["state"]["ssid"] = "HomeWifi"
        dev["room"] = ["room-hall-id" if n % 2 else "room-sauna-id"]
    secrets = {*_private(entry), "Sauna deluxe", "Hall", "HomeWifi"}
    for names in (True, False):
        made = await report.async_build(hass, entry, "devices", "day", "x", names)
        for text in (_body(made), made["file_text"], json.dumps(made["report"])):
            _no_packed_data(text)
            text = _without_hub_id(text)
            for secret in secrets:
                assert secret not in text, (names, secret)
        if not names:
            everything = [d["name"] for d in c.devices.values()] + [s["name"] for s in c.scenes.values()]
            everything += [r["config"]["name"] for r in c.rules.values()]
            models = {d.get("model") for d in c.devices.values()}
            for name in everything:
                if name not in models:
                    assert name not in _body(made) + made["file_text"], name


async def test_labels_are_english_in_swedish(hass, entry, setup):
    hass.config.language = "sv"
    made = await report.async_build(hass, entry, "connection", "week", "Det fungerar inte åäö", True)
    body = _body(made)
    assert "Problem: connection\nWhen: within the last week\n\nWhat happened:\nDet fungerar inte åäö\n" in body
    assert body.split("\n")[0].endswith(f" · sv · Hub ID {HUB_ID}") and made["report"]["ha"]["language"] == "sv"
    assert "Data the integration collected:" in body and "Hub firmware:" in body


async def test_state_of_hub_in_data(hass, entry, setup):
    c = entry.runtime_data
    c.last_update_success, c.last_exception = False, UpdateFailed("cannot reach 10.9.8.7")
    ir.async_create_issue(hass, DOMAIN, "x", is_fixable=False, severity=ir.IssueSeverity.WARNING, translation_key="some_key")
    made = await report.async_build(hass, entry, "other", "day", "", True)
    data = made["report"]["data"]
    assert data["last_poll_error"] == "cannot reach <ip>" and "some_key" in data["issues"]
    assert data["connection"] in ("local", "cloud") and data["access"] == "full" and data["loaded"] is True
    d = next(x for x in data["devices"] if x["name"] == "Air quality sensor")
    assert d["reachable"] is True and d["last_seen"].endswith("+00:00") and d["state"]["co2Ppm"] == 470
    assert {"name", "type", "manufacturer", "model", "capabilities", "reachable", "last_seen", "state"} == set(d)
    body = _body(made)
    assert "Last poll error: cannot reach <ip>\n" in body and "Open issues: some_key\n" in body
    assert "What happened:\n-\n" in body                                  # no words: a dash
    assert "  Air quality sensor (" in body and "co2Ppm=470" in body


async def test_unreachable_devices_come_before_the_others(hass, entry, setup):
    c = entry.runtime_data
    dead = next(k for k, d in c.devices.items() if d["name"] == "Desk lamp")
    c.devices[dead]["state"].update({"reachable": False, "lastSeen": 1793914039897})
    lines = _lines(await report.async_build(hass, entry, "devices", "day", "t", True))
    assert lines.index("Devices that do not answer:") < lines.index("Devices:")
    only = _section(lines, "Devices that do not answer:")
    assert len(only) == 1 and only[0].startswith("Desk lamp (") and "last seen 2026-" in only[0]
    assert not any(ln.startswith("Desk lamp") for ln in _section(lines, "Devices:"))


def _many(c, devices=150, log=40):
    for n in range(devices):
        c.devices[f"d{n:03}"] = {"name": f"Lamp {n}", "type": "LIGHT", "manufacturer": "X", "model": "M",
                                 "capabilities": {"values": ["DEVICE"]},
                                 "state": {"reachable": n % 25 != 0, "lastSeen": 1793914039897,
                                           "blob": [(n * 7919 + i * 104729) % 100003 for i in range(12)]}}
    logger = logging.getLogger(f"custom_components.{DOMAIN}.api")
    for n in range(log):
        logger.warning("problem number %d %s", n, "very long explanation " * 30)


def _shown(lines, header):
    return _section(lines, header) if header in lines else []


def _check_left_out(made, c, logged):
    """The line at the end states exactly what is missing from the lists above it."""
    lines = _lines(made)
    dead = _shown(lines, "Devices that do not answer:")
    devices = _shown(lines, "Devices:")
    log = _shown(lines, "Warnings and errors (newest first):") + _shown(lines, "Older warnings and errors:")
    rules, scenes = _shown(lines, "Rules:"), _shown(lines, "Scenes:")
    expect = {"devices": len(c.devices) - len(dead) - len(devices), "log": logged - len(log),
              "rules": len(c.rules) - len(rules), "scenes": len(c.scenes) - len(scenes)}
    expect = {k: v for k, v in expect.items() if v}
    other = made["left_out"].get("other")
    assert {k: v for k, v in made["left_out"].items() if k != "other"} == expect
    text = ", ".join(
        f"{n} {word}" for n, word in ((expect.get("devices"), "more devices"), (expect.get("log"), "log lines"),
                                       (expect.get("rules"), "rules"), (expect.get("scenes"), "scenes"),
                                       (other, "other data lines")) if n)
    text = re.sub(r"\b1 (more device|log line|rule|scene|other data line)s\b", r"1 \1", text)
    assert lines[-2] == f"Not included in this mail: {text} (they are in the report file)." and lines[-1] == ""
    return dead, devices, log


async def test_length_limit_with_many_devices_and_long_log_lines(hass, entry, setup):
    c = entry.runtime_data
    _many(c)                                                               # 150 devices and 40 long log lines
    words = "Min lampa är trasig åäö\n  och mer text"
    made = await report.async_build(hass, entry, "devices", "day", words, True)
    assert len(made["mailto"]) <= report.MAILTO_MAX == 6000 and made["fits"]
    lines = _lines(made)
    assert lines[5:7] == words.split("\n")                                 # the user's words are intact
    _, _, log = _check_left_out(made, c, 40)
    # Only the newest few log lines come before the devices, so a long log cannot push the devices out.
    assert len(log) == report.MAIL_LOG_FIRST and "Devices:" in lines and "Older warnings and errors:" not in lines
    assert lines.index("Devices that do not answer:") < lines.index("Warnings and errors (newest first):")
    assert log[0].endswith("…") and len(log[0]) <= 200
    assert "problem number 39" in log[0] and "problem number 38" in log[1]       # newest first
    assert made["left_out"]["log"] == 40 - report.MAIL_LOG_FIRST and made["left_out"]["devices"] > 0
    # Everything is in the file, with the complete JSON.
    file_text = made["file_text"]
    assert file_text.count("\n  Lamp ") == 150 and "Not included" not in file_text
    assert len(made["report"]["data"]["devices"]) == len(c.devices) and len(made["report"]["data"]["log"]) == 40


async def test_length_limit_cuts_the_device_list(hass, entry, setup, monkeypatch):
    c = entry.runtime_data
    _many(c, 150, 2)
    words = "Min lampa är trasig åäö"
    made = await report.async_build(hass, entry, "devices", "day", words, True)
    assert len(made["mailto"]) <= report.MAILTO_MAX and made["fits"] and _lines(made)[5] == words
    dead, devices, log = _check_left_out(made, c, 2)
    assert len(dead) == 6 and len(log) == 2 and 0 < len(devices) < len(c.devices) - 6
    assert made["left_out"]["devices"] == len(c.devices) - len(dead) - len(devices)
    # Stop before the first line that would not fit: a lower limit gives a shorter list, never a longer one.
    sizes = []
    for limit in (6000, 4000, 2500):
        monkeypatch.setattr(report, "MAILTO_MAX", limit)
        again = await report.async_build(hass, entry, "devices", "day", words, True)
        assert len(again["mailto"]) <= limit
        sizes.append(len(_shown(_lines(again), "Devices:")))
    assert sizes == sorted(sizes, reverse=True) and len(set(sizes)) == 3


async def test_an_area_without_devices_says_so_in_the_last_line(hass, entry, setup):
    c = entry.runtime_data
    made = await report.async_build(hass, entry, "rules", "day", "t", True)
    lines = _lines(made)
    assert "Devices:" not in lines and "Rules:" in lines and made["left_out"] == {"devices": len(c.devices)}
    assert lines[-2] == f"Not included in this mail: {len(c.devices)} more devices (they are in the report file)."


async def test_very_long_words_use_the_attach_the_file_page(hass, entry, setup):
    c = entry.runtime_data
    _many(c, 20, 3)
    words = "lång text åäö " * 900
    made = await report.async_build(hass, entry, "devices", "day", words, True)
    assert not made["fits"]
    body = _body(made)
    assert words.strip() in body                                             # never shortened
    lines = _lines(made)
    assert "Data the integration collected:" not in body and "Hub firmware" not in body
    assert lines[-2].startswith("Not included in this mail: ") and lines[-2].endswith("(they are in the report file).")
    assert f"{len(c.devices)} more devices" in lines[-2] and "3 log lines" in lines[-2]
    assert "Hub firmware: " in made["file_text"] and made["report"]["data"]["counts"]["devices"] == len(c.devices)


async def test_file_view_and_expiry(hass, hass_client, entry, setup):
    await _ready(hass, entry, setup)
    made = await report.async_build(hass, entry, "other", "day", "hello åäö", True)
    assert "authSig=" in made["file_url"]
    client = await hass_client()
    resp = await client.get(made["file_url"])
    assert resp.status == 200 and "attachment" in resp.headers["Content-Disposition"]
    text = await resp.text()
    assert text == made["file_text"]
    assert text.startswith(f"Subject: Cozify HUB HomeAssistant: other ({MANIFEST_VERSION})\nTo: support@cozify.fi\n\n"
                           f"Cozify Hub (dev) {MANIFEST_VERSION} · Home Assistant ")
    assert "\nWhat happened:\nhello åäö\n\nData the integration collected:\nHub ID: " in text
    assert "\n\nComplete data:\n  {\n    \"schema\": 3," in text
    assert _tool().decode(text)["report"]["area"] == "other"
    assert (await client.get(f"/api/{DOMAIN}/report/nope")).status == 404
    files = hass.data[f"{DOMAIN}_report"]["files"]
    for token, (_, name, body) in list(files.items()):
        files[token] = (0.0, name, body)                                  # expired
    assert (await client.get(made["file_url"])).status == 404


async def test_file_round_trip_through_the_tool(hass, entry, setup, tmp_path):
    c = entry.runtime_data
    _many(c, 40, 5)
    made = await report.async_build(hass, entry, "values", "day", "åäö\nComplete data:\nnot this", True)
    plain = tmp_path / "file.txt"
    plain.write_text(made["file_text"], encoding="utf-8")
    assert json.loads(_run_tool(plain).stdout) == made["report"]
    quoted = tmp_path / "q.eml"
    quoted.write_text("Hej\r\n" + "".join(f"> {ln}\r\n" for ln in made["file_text"].split("\n")) + "Mvh\r\n",
                      encoding="utf-8", newline="")
    assert json.loads(_run_tool(quoted).stdout) == made["report"]
    fixture = tmp_path / "fixture.json"
    _run_tool(plain, "--fixture", str(fixture))
    saved = json.loads(fixture.read_text(encoding="utf-8"))
    assert saved["report"]["text"] == "" and saved["data"] == made["report"]["data"]


def test_tool_still_reads_an_old_packed_block(tmp_path):
    import base64
    import zlib

    old = {"schema": 2, "product": "hub", "kind": "problem", "report": {"text": "x"}, "data": {"n": list(range(300))}}
    raw = base64.b64encode(zlib.compress(json.dumps(old).encode(), 9)).decode()
    block = ["-----BEGIN COZIFY HOMEASSISTANT REPORT-----", *(raw[i:i + 76] for i in range(0, len(raw), 76)),
             "-----END COZIFY HOMEASSISTANT REPORT-----"]
    src = tmp_path / "old.eml"
    src.write_text("Hej\r\n> What happened:\r\n" + "".join(f"> {ln}\r\n" for ln in block) + "Mvh\r\n",
                   encoding="utf-8", newline="")
    assert json.loads(_run_tool(src).stdout) == old
    empty = tmp_path / "none.txt"
    empty.write_text("nothing here", encoding="utf-8")
    assert subprocess.run([sys.executable, "-I", str(TOOL), str(empty)], capture_output=True, text=True).returncode != 0


async def test_new_device_area_has_the_raw_state_of_the_new_families(hass, entry, ctl):
    c = entry.runtime_data
    made = await report.async_build(hass, entry, "new_device", "day", "my curtain", True)
    assert made["subject"] == f"Cozify HUB HomeAssistant: new device type ({MANIFEST_VERSION})"
    assert "Problem: new device type\n" in _body(made)
    by_name = {d["name"]: d for d in made["report"]["data"]["devices"]}
    curtain, aircon = by_name["Curtain"], by_name["Heat pump"]
    assert curtain["state"]["liftPct"] == 30 and curtain["state"]["tiltPct"] == 10
    assert curtain["state"]["type"] == "STATE_SHUTTER" and "mode_capabilities" not in curtain
    assert aircon["state"]["mode"] == "heat" and aircon["mode_capabilities"] == EXTRA[AIRCON]["mode_capabilities"]
    assert "mode_capabilities" not in by_name["Desk lamp"]
    lines = _lines(made)
    listed = _section(lines, "Devices:")
    assert len(listed) == len(EXTRA)                                          # only the new families in the mail
    assert not any(ln.startswith(("Desk lamp", "Air quality")) for ln in listed)
    curtain_line = next(ln for ln in listed if ln.startswith("Curtain ("))
    assert "liftPct=30" in curtain_line and "tiltPct=10" in curtain_line and "type=STATE_SHUTTER" in curtain_line
    aircon_line = next(ln for ln in listed if ln.startswith("Heat pump ("))
    assert "mode=heat" in aircon_line and "mode_capabilities=[{" in aircon_line and '"tempMax":30' in aircon_line
    assert made["left_out"]["devices"] == len(c.devices) - len(EXTRA)         # the others are in the file only
    assert "\n  Desk lamp (" in made["file_text"]


async def test_devices_area_puts_the_new_families_first_and_values_area_does_not(hass, entry, ctl):
    c = entry.runtime_data
    made = await report.async_build(hass, entry, "devices", "day", "t", True)
    listed = _section(_lines(made), "Devices:")
    assert len(listed) == len(c.devices) and made["left_out"] == {}
    front = {ln.split(" (")[0] for ln in listed[:len(EXTRA)]}
    assert front == {d["name"] for d in EXTRA.values()}
    assert "mode_capabilities" in next(d for d in made["report"]["data"]["devices"] if d["name"] == "Heat pump")
    other = await report.async_build(hass, entry, "values", "day", "t", True)
    assert not any("mode_capabilities" in d for d in other["report"]["data"]["devices"])
    assert any(CURTAIN in c.devices and ln.startswith("Curtain (") for ln in _section(_lines(other), "Devices:"))


async def test_log_capture_is_capped_at_40(hass, entry, setup):
    log = logging.getLogger(f"custom_components.{DOMAIN}.api")
    for n in range(55):
        log.warning("problem number %d", n)
    log.error("last one")
    log.info("not kept")
    made = await report.async_build(hass, entry, "other", "day", "", True)
    data = made["report"]["data"]
    assert len(data["log"]) == 40 and data["log"][-1].endswith("ERROR api: last one")
    assert "problem number 16" in data["log"][0] and not any("not kept" in ln for ln in data["log"])
    lines = _lines(made)
    shown = _section(lines, "Warnings and errors (newest first):")
    assert len(shown) == report.MAIL_LOG_FIRST and shown[0].endswith("ERROR api: last one")
    older = _section(lines, "Older warnings and errors:")
    assert len(shown) + len(older) == 40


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


async def test_report_flow_changes_no_option_and_reloads_nothing_also_with_an_old_marker(hass, entry, ctl):
    """A stored beta_reported option from earlier versions is ignored; finishing the pages still changes nothing."""
    await _ready(hass, entry, ctl)
    hass.config_entries.async_update_entry(entry, options={**entry.options, "beta_reported": "0.6.0"})
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    coordinator, options = entry.runtime_data, dict(entry.options)
    flow = await hass.config_entries.options.async_init(entry.entry_id)
    step = await hass.config_entries.options.async_configure(flow["flow_id"], {"next_step_id": "report_problem"})
    step = await hass.config_entries.options.async_configure(step["flow_id"], {
        "report_area": "new_device", "report_when": "today", "report_text": "Curtain stops halfway", "report_names": False})
    assert step["step_id"] == "report_fits"
    done = await hass.config_entries.options.async_configure(step["flow_id"], {})
    await hass.async_block_till_done()
    assert done["type"] is FlowResultType.CREATE_ENTRY and dict(entry.options) == options
    assert entry.runtime_data is coordinator
    made = await report.async_build(hass, entry, "new_device", "today", "x", False)
    assert "beta_reported" not in made["report"]["data"]["options"] and "Options: invert_covers=false\n" in _body(made)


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


async def test_report_works_when_the_component_sets_up_the_entry(hass, entry, fake_hub, hass_client, hass_ws_client):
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
    assert resp.status == 200 and _tool().decode(await resp.text())["kind"] == "problem"
    await client.send_json({"id": 1, "type": f"{DOMAIN}/dashboard"})
    assert (await client.receive_json())["result"]["problem_report"] is True


async def test_unloaded_hub_still_reports(hass, entry):
    from homeassistant.loader import async_get_integration

    await async_get_integration(hass, DOMAIN)
    made = await report.async_build(hass, entry, "connection", "day", "never connects", True)
    data = made["report"]["data"]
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
        assert "new_device" in d["selector"]["report_area"]["options"]
        assert "issues" not in d and "beta_answer" not in d["selector"]  # the beta test programme is gone
        for key in ("report_fits", "report_file"):
            text = json.dumps(steps[key], ensure_ascii=False).lower()
            assert "block" not in text and "blocket" not in text and "tietolohko" not in text, (name, key)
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
