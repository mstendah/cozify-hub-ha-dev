"""Beta programme: families, anonymous report (kind "beta" of the shared standard), email, repair flow, button."""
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

from custom_components.cozify_hub_dev import beta, report
from custom_components.cozify_hub_dev.const import DOMAIN

from .conftest import HUB_ID
from .test_controls import CURTAIN, EXTRA

MANIFEST_VERSION = json.loads(
    (Path(__file__).parents[1] / "custom_components" / "cozify_hub_dev" / "manifest.json").read_text())["version"]

# Reuse the hub with all beta families (fixtures ctl, ro_ctl, with_controls).
pytest_plugins = ["tests.test_controls"]

TOOL = Path(__file__).parent.parent / "tools" / "decode_report.py"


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
    made = beta.build_report(hass, entry, answers, "Hall thermostat is fine")
    assert made["schema"] == 1 and made["product"] == "hub" and made["kind"] == "beta"
    assert made["integration"]["version"] == MANIFEST_VERSION and made["integration"]["domain"] == DOMAIN
    data = made["data"]
    assert data["hub_firmware"] == "1.14.12.20"
    assert data["invert_covers"] is False
    assert data["families"]["cover"] == 2
    assert data["answers"] == answers
    assert made["report"]["text"] == "[name] is fine"
    assert len(data["beta_devices"]) == len(EXTRA)
    assert {"issues", "log"} <= set(data) and "beta_test" in data["issues"]

    names = [d["name"] for d in c.devices.values()] + [r["name"] for r in c.rooms.values()]
    names += [s["name"] for s in c.scenes.values()] + [r["config"]["name"] for r in c.rules.values()]
    names += ["Test Hub", "a@example.com", "192.0.2.10", "cloud_token"]
    # The encoded block is compressed, so check the readable JSON; the block itself is checked by decoding.
    dump = json.dumps(report.decode(report.encode(made))) + json.dumps(made)
    for name in names:
        assert name not in dump, name
    for ident in list(c.devices) + list(c.rooms) + list(c.scenes) + list(c.rules) + [HUB_ID]:
        assert ident not in dump, ident


def test_encode_decode_round_trip_through_email():
    data = {"a": 1, "text": "åäö " * 400, "n": [1, 2, {"x": None}]}
    block = report.encode(data)
    lines = block.split("\n")
    assert lines[0] == "-----BEGIN COZIFY HOMEASSISTANT REPORT-----" and lines[-1] == "-----END COZIFY HOMEASSISTANT REPORT-----"
    assert all(len(ln) == 76 for ln in lines[1:-2]) and len(lines[-2]) <= 76
    assert report.decode(block) == data
    mail = "Hello\r\n\r\n" + "\r\n".join(f"> > {ln}" for ln in lines) + "\r\n-- \r\nSent from my phone\r\n"
    assert report.decode(mail) == data
    with pytest.raises(ValueError):
        report.decode("nothing here")
    with pytest.raises((ValueError, zlib.error)):
        report.decode(block.replace(lines[2], "AAAA" + lines[2][4:]))


def _body(url):
    parts = urlsplit(url)
    assert parts.scheme == "mailto" and parts.path == "support@cozify.fi"
    query = parse_qs(parts.query, keep_blank_values=True)
    return unquote(parts.query.split("subject=")[1].split("&")[0]), query["body"][0]


async def test_beta_mail_follows_the_standard(hass: HomeAssistant, entry, ctl):
    answers = {"cover": {"open_is_100": "no"}, "aircon": {"modes_correct": "not_tested"}}
    made = beta.build_mail(hass, entry, answers, "Works\nmostly")
    subject, body = _body(made["mailto"])
    assert subject == made["subject"] == f"Cozify HUB HomeAssistant: beta test ({MANIFEST_VERSION})"
    lines = body.split("\n")
    assert lines[0].startswith(f"Cozify Hub (dev) {MANIFEST_VERSION} · Home Assistant ")
    assert lines[1] == "Problem: beta test" and lines[2] == "When: -" and lines[4] == "What happened:"
    assert "Works\nmostly" in body and "Does 100 % mean fully open? no" in body
    assert body.index("What happened:") < body.index("Answers:") < body.index(report.KEEP_TEXT) < body.index(report.BEGIN)
    got = report.decode(body)
    assert got == made["report"] and got["kind"] == "beta" and got["product"] == "hub"
    assert got["data"]["answers"] == answers and got["report"]["text"] == "Works\nmostly"
    assert made["fits"] and len(made["mailto"]) <= report.MAILTO_MAX


async def test_beta_report_too_long_for_the_mail(hass: HomeAssistant, entry, ctl):
    made = beta.build_mail(hass, entry, {"cover": {"open_is_100": "yes"}}, "long note " * 900)
    assert not made["fits"] and report.BEGIN not in made["body"]
    assert report.NO_FIT_TEXT in made["body"] and "Does 100 % mean fully open? yes" in made["body"]
    assert made["report"]["data"]["answers"]["cover"]["open_is_100"] == "yes"  # the file has it all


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
    holders = res["description_placeholders"]
    # the repairs component brings the web server in tests; without one the step has no file line
    assert res["step_id"] == ("send" if "download" in holders else "send_without_file")
    assert holders["email"] == "support@cozify.fi" and holders["mailto"].startswith("mailto:support@cozify.fi?")
    _, body = _body(holders["mailto"])
    got = report.decode(body)
    assert got["kind"] == "beta"
    assert got["data"]["answers"]["cover"] == {"open_is_100": "yes", "position_follows": "not_tested",
                                               "tilt_works": "not_tested"}
    assert got["data"]["answers"]["aircon"]["modes_correct"] == "no"
    assert got["report"]["text"] == "Fine"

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
    assert link.startswith(f"/api/{DOMAIN}/report/") and "?authSig=" in link
    client = await hass_client()
    resp = await client.get(link)
    assert resp.status == 200
    assert "cozify-hub-beta-" in resp.headers["Content-Disposition"]
    text = await resp.text()
    assert text.startswith(f"Subject: Cozify HUB HomeAssistant: beta test ({MANIFEST_VERSION})\nTo: support@cozify.fi\n\n")
    assert report.decode(text)["data"]["answers"]["cover"]["open_is_100"] == "yes"
    # the same report as in the mail
    assert report.decode(_body(res["description_placeholders"]["mailto"])[1])["data"] == report.decode(text)["data"]


# -- decode tool -----------------------------------------------------------------------------------------------
async def test_decode_tool_reads_a_quoted_crlf_mail_with_a_beta_report(hass: HomeAssistant, entry, ctl, tmp_path):
    made = beta.build_mail(hass, entry, {"cover": {"open_is_100": "yes"}}, "Fine")
    block = made["body"].split("\n")
    mail = tmp_path / "mail.txt"
    mail.write_text("Hi\r\n" + "\r\n".join("> " + ln for ln in block) + "\r\n", encoding="utf-8", newline="")
    out = subprocess.run([sys.executable, "-I", str(TOOL), str(mail)], capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == made["report"]
    # the downloaded file form
    fixture = tmp_path / "fixture.json"
    subprocess.run([sys.executable, "-I", str(TOOL), str(mail), "--fixture", str(fixture)], check=True,
                   capture_output=True)
    saved = json.loads(fixture.read_text(encoding="utf-8"))
    assert saved["report"]["text"] == "" and saved["kind"] == "beta"
    mail.write_text("no report here", encoding="utf-8")
    assert subprocess.run([sys.executable, "-I", str(TOOL), str(mail)], capture_output=True, text=True).returncode != 0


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
    expected = {p for p in _leaves(en) if p.startswith(("issues.", "entity.button.", "selector.", "options."))}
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
