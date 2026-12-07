"""Beta programme: families, anonymous report, email link, repair flow, button, decode tool."""
from __future__ import annotations

import copy
import json
import subprocess
import sys
import zlib
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component

from custom_components.cozify_hub_dev import beta
from custom_components.cozify_hub_dev.const import DOMAIN

from .conftest import HUB_ID
from .test_controls import CURTAIN, EXTRA

MANIFEST_VERSION = json.loads(
    (Path(__file__).parents[1] / "custom_components" / "cozify_hub_dev" / "manifest.json").read_text())["version"]

# Reuse the hub with all beta families (fixtures ctl, ro_ctl, with_controls).
pytest_plugins = ["tests.test_controls"]

TOOL = Path(__file__).parent.parent / "tools" / "decode_beta_report.py"


def issue(hass, entry):
    return ir.async_get(hass).async_get_issue(DOMAIN, f"beta_test_{entry.entry_id}")


def button_id(hass):
    return er.async_get(hass).async_get_entity_id("button", DOMAIN, f"{HUB_ID}_beta_report")


async def run_flow(hass, entry, answers=None, notes="", submit=True):
    """Walk the repair flow; returns (flow manager, final or last result)."""
    assert await async_setup_component(hass, "repairs", {})
    mgr = hass.data["repairs"]["flow_manager"]
    res = await mgr.async_init(DOMAIN, data={"issue_id": issue(hass, entry).issue_id})
    assert res["step_id"] == "intro"
    res = await mgr.async_configure(res["flow_id"], {})
    assert res["step_id"] == "questions"
    res = await mgr.async_configure(res["flow_id"], {**(answers or {}), "notes": notes})
    assert res["step_id"] in ("send", "send_without_file")
    if not submit:
        return mgr, res
    return mgr, await mgr.async_configure(res["flow_id"], {})


# -- families and questions -------------------------------------------------------------------------------------
async def test_families_and_questions(hass: HomeAssistant, entry, ctl):
    c = entry.runtime_data
    assert beta.families(c) == {"cover": 2, "valve": 1, "fan": 2, "aircon": 1, "values": 3}
    q = beta.questions_for(c)
    assert q["cover"] == ["open_is_100", "position_follows", "tilt_works"]
    assert q["aircon"] == ["modes_correct", "fan_correct", "temperature_correct"]
    # Without a device that tilts the tilt question is not asked.
    for dev in c.devices.values():
        dev["capabilities"]["values"] = [x for x in dev["capabilities"]["values"] if x != "TILT"]
    assert "tilt_works" not in beta.questions_for(c)["cover"]


async def test_default_hub_has_no_beta(hass: HomeAssistant, entry, setup):
    assert beta.families(entry.runtime_data) == {}
    assert issue(hass, entry) is None
    assert button_id(hass) is None


# -- report ----------------------------------------------------------------------------------------------------
async def test_report_is_anonymous(hass: HomeAssistant, entry, with_controls):
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    c = entry.runtime_data
    for n, dev_id in enumerate(list(c.devices)):
        c.devices[dev_id] = {**copy.deepcopy(c.devices[dev_id]), "model": f"Model {n}"}
    c.devices[CURTAIN]["state"]["note"] = "Moved by Office"
    c.devices[CURTAIN]["room"] = [next(iter(c.rooms))]

    answers = {"cover": {"open_is_100": "yes"}}
    report = beta.build_report(hass, entry, answers, "Hall thermostat is fine")
    assert report["integration_version"] == MANIFEST_VERSION
    assert report["hub_firmware"] == "1.14.12.20"
    assert report["invert_covers"] is False
    assert report["families"]["cover"] == 2
    assert report["answers"] == answers
    assert report["notes"] == "[name] is fine"
    assert len(report["beta_devices"]) == len(EXTRA)

    names = [d["name"] for d in c.devices.values()] + [r["name"] for r in c.rooms.values()]
    names += [s["name"] for s in c.scenes.values()] + [r["config"]["name"] for r in c.rules.values()]
    names += ["Test Hub", "a@example.com", "192.0.2.10", "cloud_token"]
    # The encoded block is compressed, so check the readable JSON; the block itself is checked by decoding.
    dump = json.dumps(beta.decode_report(beta.encode_report(report))) + json.dumps(report)
    for name in names:
        assert name not in dump, name
    for ident in list(c.devices) + list(c.rooms) + list(c.scenes) + list(c.rules) + [HUB_ID]:
        assert ident not in dump, ident


def test_encode_decode_round_trip_through_email():
    report = {"a": 1, "text": "åäö " * 400, "n": [1, 2, {"x": None}]}
    block = beta.encode_report(report)
    lines = block.split("\n")
    assert lines[0] == beta.BEGIN and lines[-1] == beta.END
    assert all(len(ln) <= 76 for ln in lines[1:-1])
    assert beta.decode_report(block) == report
    mail = "Hello\r\n\r\n" + "\r\n".join(f"> > {ln}" for ln in lines) + "\r\n-- \r\nSent from my phone\r\n"
    assert beta.decode_report(mail) == report
    with pytest.raises(ValueError):
        beta.decode_report("nothing here")
    broken = block.replace(lines[2], "AAAA" + lines[2][4:])
    with pytest.raises(ValueError):
        beta.decode_report(broken)


def _body(url):
    parts = urlsplit(url)
    assert parts.scheme == "mailto" and parts.path == "support@cozify.fi"
    query = parse_qs(parts.query, keep_blank_values=True)
    return unquote(parts.query.split("subject=")[1].split("&")[0]), query["body"][0]


def test_mailto():
    report = {"integration_version": MANIFEST_VERSION, "home_assistant_version": "2026.10.4", "hub_firmware": "1.2",
              "invert_covers": True, "families": {"cover": 2, "aircon": 1},
              "answers": {"cover": {"open_is_100": "no"}, "aircon": {"modes_correct": "not_tested"}},
              "notes": "Works\nmostly", "beta_devices": [{"id": "dev-1", "state": {"liftPct": 30}}]}
    subject, body = _body(beta.mailto_url(report, "sv"))
    assert subject == f"Cozify Hub beta report ({MANIFEST_VERSION}: cover, aircon)"
    assert "Betatestrapport" in body
    assert "Does 100 % mean fully open? no" in body and "Works\r\nmostly" in body
    assert beta.decode_report(body) == report

    big = {**report, "beta_devices": [{"id": f"dev-{i}", "state": {"v": zlib.crc32(bytes([i % 256, i // 256])) * i}}
                                    for i in range(2000)]}
    url = beta.mailto_url(big)
    assert len(url) <= 6000
    _, body = _body(url)
    assert beta.BEGIN not in body and "cozify-hub-beta-report.json" in body
    assert "Does 100 % mean fully open? no" in body


# -- repair issue, flow and button ---------------------------------------------------------------------------
async def test_issue_flow_button(hass: HomeAssistant, entry, ctl):
    iss = issue(hass, entry)
    assert iss is not None and iss.is_fixable and not iss.is_persistent
    assert iss.severity == ir.IssueSeverity.WARNING and iss.translation_key == "beta_test"
    assert iss.translation_placeholders["hub"] == "Test Hub"
    assert "curtains and blinds" in iss.translation_placeholders["families"]
    assert button_id(hass) is not None

    mgr, res = await run_flow(hass, entry, {"cover_open_is_100": "yes", "aircon_modes_correct": "no"},
                              notes="Fine", submit=False)
    assert res["step_id"] == "send_without_file"  # no web server in tests
    holders = res["description_placeholders"]
    assert holders["email"] == "support@cozify.fi" and holders["mailto"].startswith("mailto:support@cozify.fi?")
    _, body = _body(holders["mailto"])
    report = beta.decode_report(body)
    assert report["answers"]["cover"] == {"open_is_100": "yes", "position_follows": "not_tested",
                                          "tilt_works": "not_tested"}
    assert report["answers"]["aircon"]["modes_correct"] == "no"
    assert report["notes"] == "Fine"
    assert hass.data[f"{DOMAIN}_beta_reports"][entry.entry_id] == report

    options_before = {**entry.options}
    hass.config_entries.async_update_entry(entry, options={**options_before, "invert_covers": True})
    await hass.async_block_till_done()  # a real option change reloads
    assert entry.state.name == "LOADED"
    hass.config_entries.async_update_entry(entry, options=options_before)
    await hass.async_block_till_done()
    res = await run_flow(hass, entry, submit=True)
    res = res[1]
    assert res["type"] == "create_entry"
    await hass.async_block_till_done()
    assert entry.options["beta_reported"] == MANIFEST_VERSION
    assert issue(hass, entry) is None
    assert entry.state.name == "LOADED"


async def test_marker_does_not_reload_or_lose_options(hass: HomeAssistant, entry, with_controls):
    hass.config_entries.async_update_entry(entry, options={"invert_covers": True, "host": "h"})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    coordinator = entry.runtime_data
    assert issue(hass, entry) is not None

    await run_flow(hass, entry)
    await hass.async_block_till_done()
    assert entry.runtime_data is coordinator  # not reloaded
    assert entry.options == {"invert_covers": True, "host": "h", "beta_reported": MANIFEST_VERSION}
    assert issue(hass, entry) is None

    # A reload (same version) does not bring the issue back ...
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert issue(hass, entry) is None
    assert entry.options["beta_reported"] == MANIFEST_VERSION
    # ... pressing the button does.
    await hass.services.async_call("button", "press", {"entity_id": button_id(hass)}, blocking=True)
    assert issue(hass, entry) is not None
    # A newer version asks again.
    hass.config_entries.async_update_entry(entry, options={**entry.options, "beta_reported": "0.5.7"})
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert issue(hass, entry) is not None


async def test_unload_removes_issue(hass: HomeAssistant, entry, ctl):
    assert issue(hass, entry) is not None
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert issue(hass, entry) is None


async def test_programme_switch(hass: HomeAssistant, entry, with_controls, monkeypatch):
    monkeypatch.setattr(beta, "BETA_PROGRAM", False)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert issue(hass, entry) is None and button_id(hass) is None


async def test_button_in_read_only_mode(hass: HomeAssistant, ro_entry, ro_ctl):
    assert button_id(hass) is not None
    assert issue(hass, ro_entry) is not None


async def test_download_view(hass: HomeAssistant, hass_client, entry, with_controls):
    assert await async_setup_component(hass, "http", {})
    assert await async_setup_component(hass, DOMAIN, {})  # sets up the entry too
    await hass.async_block_till_done()
    mgr, res = await run_flow(hass, entry, {"cover_open_is_100": "yes"}, submit=False)
    assert res["step_id"] == "send"
    link = res["description_placeholders"]["download"]
    assert link.startswith(f"/api/{DOMAIN}/beta_report/{entry.entry_id}?authSig=")
    client = await hass_client()
    resp = await client.get(link)
    assert resp.status == 200
    assert "cozify-hub-beta-report.json" in resp.headers["Content-Disposition"]
    assert (await resp.json())["answers"]["cover"]["open_is_100"] == "yes"


# -- decode tool ------------------------------------------------------------------------------------------------
def test_decode_tool(tmp_path):
    report = {"integration_version": MANIFEST_VERSION, "families": {"cover": 1, "aircon": 1}, "answers": {}, "notes": "",
              "beta_devices": [{"id": "dev-1", "capabilities": ["DEVICE", "LIFT"], "state": {"liftPct": 30}},
                               {"id": "dev-2", "capabilities": ["AIRCON"], "state": {"mode": "heat"}},
                               {"id": "dev-3", "capabilities": ["LIFT", "SHUTTER"], "state": {}}]}
    block = beta.encode_report(report).split("\n")
    mail = tmp_path / "mail.txt"
    mail.write_text("Hi\r\n" + "\r\n".join("> " + ln for ln in block) + "\r\n", encoding="utf-8")
    out = subprocess.run([sys.executable, "-I", str(TOOL), str(mail), "--fixture", str(tmp_path / "fx")],
                         capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == report
    assert sorted(p.name for p in (tmp_path / "fx").iterdir()) == [
        "beta_aircon_1.json", "beta_cover_1.json", "beta_cover_2.json"]
    assert json.loads((tmp_path / "fx" / "beta_aircon_1.json").read_text())["state"] == {"mode": "heat"}

    # stdin, a raw .eml with quoted-printable body, and a file without a report
    assert subprocess.run([sys.executable, "-I", str(TOOL)], input=mail.read_text(), capture_output=True,
                          text=True).returncode == 0
    qp = "\n".join(ln.replace("=", "=3D") for ln in block)
    eml = ("From: a@example.com\nContent-Type: text/plain; charset=utf-8\nContent-Transfer-Encoding: quoted-printable"
           "\n\n" + qp + "\n")
    p = tmp_path / "m.eml"
    p.write_text(eml)
    assert json.loads(subprocess.run([sys.executable, "-I", str(TOOL), str(p)], capture_output=True, text=True,
                                     check=True).stdout) == report
    p.write_text("no report")
    assert subprocess.run([sys.executable, "-I", str(TOOL), str(p)], capture_output=True, text=True).returncode == 1


# -- texts ----------------------------------------------------------------------------------------------------
def _leaves(d, prefix=""):
    for k, v in d.items():
        if isinstance(v, dict):
            yield from _leaves(v, f"{prefix}{k}.")
        else:
            yield f"{prefix}{k}"


def test_beta_texts_complete_in_every_language():
    folder = Path(beta.__file__).parent
    en = json.loads((folder / "translations" / "en.json").read_text(encoding="utf-8"))
    assert en == json.loads((folder / "strings.json").read_text(encoding="utf-8"))
    expected = {p for p in _leaves(en) if p.startswith(("issues.", "entity.button.", "selector.beta_answer"))}
    fields = {f"issues.beta_test.fix_flow.step.questions.data.{fam}_{q}" for fam, qs in beta.QUESTIONS.items()
              for q in qs}
    assert fields <= expected
    for lang in ("sv", "fi"):
        text = json.loads((folder / "translations" / f"{lang}.json").read_text(encoding="utf-8"))
        assert set(_leaves(text)) == expected, lang
        raw = json.dumps(text, ensure_ascii=False)
        assert "'" not in raw.replace("\\'", "")  # an apostrophe breaks ICU message formatting
        assert beta.FAMILY_LABELS[lang].keys() == beta.FAMILY_LABELS["en"].keys()
    for lang in ("en", "sv", "fi"):
        steps = json.loads((folder / "translations" / f"{lang}.json").read_text(encoding="utf-8"))
        send = steps["issues"]["beta_test"]["fix_flow"]["step"]
        for step in ("send", "send_without_file"):
            assert "{mailto}" in send[step]["description"] and "{email}" in send[step]["description"]
        assert "{download}" in send["send"]["description"]
        assert "{download}" not in send["send_without_file"]["description"]


async def test_ignore_survives_a_reload(hass, ctl):  # noqa: F811
    from homeassistant.helpers import issue_registry as ir

    from custom_components.cozify_hub_dev import beta
    from custom_components.cozify_hub_dev.const import DOMAIN

    entry = hass.config_entries.async_entries(DOMAIN)[0]
    reg = ir.async_get(hass)
    reg.async_ignore(DOMAIN, beta.issue_id(entry), True)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    issue = reg.async_get_issue(DOMAIN, beta.issue_id(entry))
    assert issue is not None and issue.dismissed_version is not None
