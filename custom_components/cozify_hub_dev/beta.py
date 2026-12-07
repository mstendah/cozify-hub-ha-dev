"""Beta testing programme: a guided check of the device families built from the API documentation.

The tester answers a few questions in a repair flow and gets a ready-made email to support. Home Assistant cannot
send email, so the tester's own mail app does; nothing is ever sent automatically. The report is anonymous (no
names, ids, tokens, address or email) and travels as a compressed text block that `tools/decode_beta_report.py`
turns back into JSON.
"""

from __future__ import annotations

import base64
import json
import re
import textwrap
import zlib
from typing import Any
from urllib.parse import quote

from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.const import __version__ as HA_VERSION
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.loader import async_get_loaded_integration

from . import controls
from .const import CONF_BETA_REPORTED, CONF_INVERT_COVERS, DOMAIN
from .diagnostics import Anonymizer, anonymous_beta_devices

# One switch to turn the whole programme off (no repair issue, no button) for a production build.
BETA_PROGRAM = True
SUPPORT_EMAIL = "support@cozify.fi"
ISSUE_PREFIX = "beta_test_"
DOCS_URL = "https://github.com/mstendah/cozify-hub-ha-dev/blob/main/docs/BETA_TESTING.md"
REPORT_FILE = "cozify-hub-beta-report.json"
DOWNLOAD_URL = f"/api/{DOMAIN}/beta_report/{{}}"
REPORT_SCHEMA = 1
MAX_MAILTO = 6000

BEGIN = "-----BEGIN COZIFY HUB BETA REPORT-----"
END = "-----END COZIFY HUB BETA REPORT-----"

ANSWERS = ("yes", "no", "not_tested")
NOT_TESTED = "not_tested"

FAMILIES = ("cover", "valve", "fan", "aircon", "values")

# Question keys per family; each is answered yes / no / not_tested.
QUESTIONS: dict[str, tuple[str, ...]] = {
    "cover": ("open_is_100", "position_follows", "tilt_works"),
    "valve": ("position_correct",),
    "fan": ("modes_correct", "speed_correct"),
    "aircon": ("modes_correct", "fan_correct", "temperature_correct"),
    "values": ("values_correct",),
}

# English wording, used in the email body (the flow shows its own translated wording).
QUESTION_TEXT = {
    "cover": {
        "open_is_100": "Does 100 % mean fully open?",
        "position_follows": "Does the position follow the curtain while it moves?",
        "tilt_works": "Does the tilt (slats) work?",
    },
    "valve": {"position_correct": "Does the valve open and close as shown (100 % = fully open)?"},
    "fan": {"modes_correct": "Do the operating modes match what the unit does?",
            "speed_correct": "Do the fan speeds match what the fan does?"},
    "aircon": {"modes_correct": "Do the modes (cool, heat, ...) do what they say?",
               "fan_correct": "Do the fan settings work?",
               "temperature_correct": "Does the target temperature match the unit?"},
    "values": {"values_correct": "Do setpoints, values, volumes and mute switches work?"},
}

FAMILY_LABELS = {
    "en": {"cover": "curtains and blinds", "valve": "valves", "fan": "ventilation and fans",
           "aircon": "air conditioners", "values": "setpoints and values"},
    "sv": {"cover": "gardiner och persienner", "valve": "ventiler", "fan": "ventilation och fläktar",
           "aircon": "luftkonditionering", "values": "börvärden och värden"},
    "fi": {"cover": "verhot ja markiisit", "valve": "venttiilit", "fan": "ilmanvaihto ja tuulettimet",
           "aircon": "ilmastointilaitteet", "values": "asetusarvot ja arvot"},
}

# First line of the email body, in the tester's language.
LEAD = {
    "en": "Beta test report from Cozify Hub for Home Assistant. Please send the email as it is: the block at the "
          "end is what we read.",
    "sv": "Betatestrapport från Cozify Hub för Home Assistant. Skicka mejlet som det är: blocket i slutet är det "
          "vi läser.",
    "fi": "Beta-testiraportti: Cozify Hub for Home Assistant. Lähetä viesti sellaisenaan: viestin lopussa oleva "
          "lohko on se, jonka me luemme.",
}
TOO_LONG = "The report was too long for this email. Please attach the downloaded file " + REPORT_FILE + " instead."


# -- which families are present ---------------------------------------------------------------------------------
def families(coordinator) -> dict[str, int]:
    """Beta families present on the hub, with the number of devices in each."""
    counts = dict.fromkeys(FAMILIES, 0)
    for dev_id in coordinator.devices:
        caps = set(coordinator.capabilities(dev_id))
        for name, fam_caps in (("cover", controls.COVER_CAPS), ("valve", controls.VALVE_CAPS),
                               ("fan", controls.FAN_CAPS), ("aircon", controls.AIRCON_CAPS)):
            if caps & fam_caps:
                counts[name] += 1
        if controls.control_defs(caps, "number") or controls.control_defs(caps, "switch"):
            counts["values"] += 1
    return {k: v for k, v in counts.items() if v}


def has_tilt(coordinator) -> bool:
    return any("TILT" in coordinator.capabilities(d) for d in coordinator.devices)


def questions_for(coordinator) -> dict[str, list[str]]:
    """The questions to ask: only for families present, tilt only when a device can tilt."""
    present = families(coordinator)
    tilt = has_tilt(coordinator)
    return {
        fam: [q for q in QUESTIONS[fam] if q != "tilt_works" or tilt]
        for fam in FAMILIES if fam in present
    }


def family_labels(names, lang: str) -> str:
    labels = FAMILY_LABELS.get(lang, FAMILY_LABELS["en"])
    return ", ".join(labels[n] for n in names)


# -- the report -------------------------------------------------------------------------------------------------
def integration_version(hass: HomeAssistant) -> str:
    return str(async_get_loaded_integration(hass, DOMAIN).version)


def build_report(hass: HomeAssistant, entry, answers: dict[str, dict[str, str]] | None = None,
                 notes: str = "") -> dict[str, Any]:
    """The anonymous report. Contains no name, id, token, address or email."""
    c = entry.runtime_data
    anon = Anonymizer(c)
    return {
        "schema": REPORT_SCHEMA,
        "integration_version": integration_version(hass),
        "home_assistant_version": HA_VERSION,
        "hub_firmware": c.client.version,
        "invert_covers": bool(entry.options.get(CONF_INVERT_COVERS, False)),
        "families": families(c),
        "answers": answers or {},
        "notes": anon.scrub((notes or "").strip()),
        "beta_devices": anonymous_beta_devices(c, anon),
    }


def encode_report(report: dict[str, Any]) -> str:
    raw = json.dumps(report, separators=(",", ":"), sort_keys=True, ensure_ascii=True).encode()
    body = base64.b64encode(zlib.compress(raw, 9)).decode()
    return "\n".join([BEGIN, *textwrap.wrap(body, 76), END])


_QUOTE_PREFIX = re.compile(r"^[>\s]+")


def decode_report(text: str) -> dict[str, Any]:
    """Find the report block anywhere in a text (email body, quoted, CRLF) and decode it."""
    lines = [_QUOTE_PREFIX.sub("", ln).strip() for ln in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    try:
        start = next(i for i, ln in enumerate(lines) if ln == BEGIN)
        stop = next(i for i in range(start + 1, len(lines)) if lines[i] == END)
    except StopIteration:
        raise ValueError("no Cozify Hub beta report block found") from None
    try:
        data = zlib.decompress(base64.b64decode("".join(lines[start + 1:stop])))
        return json.loads(data)
    except (ValueError, zlib.error) as err:  # binascii.Error is a ValueError
        raise ValueError(f"the report block is damaged: {err}") from err


def _answer_lines(report: dict[str, Any]) -> list[str]:
    lines = []
    for fam, qs in (report.get("answers") or {}).items():
        lines.append(f"{fam}:")
        for key, answer in qs.items():
            text = QUESTION_TEXT.get(fam, {}).get(key, key)
            lines.append(f"  {text} {answer}")
    return lines


def mailto_url(report: dict[str, Any], lang: str = "en") -> str:
    """mailto link to support with a readable summary and the encoded block (left out when too long)."""
    fams = list(report.get("families") or {})
    subject = f"Cozify Hub beta report ({report.get('integration_version')}: {', '.join(fams)})"
    head = [
        LEAD.get(lang, LEAD["en"]), "",
        f"Integration: {report.get('integration_version')}",
        f"Home Assistant: {report.get('home_assistant_version')}",
        f"Hub firmware: {report.get('hub_firmware')}",
        f"Reverse curtain positions: {'yes' if report.get('invert_covers') else 'no'}",
        "Devices: " + ", ".join(f"{k} {v}" for k, v in (report.get("families") or {}).items()),
        "", *_answer_lines(report),
    ]
    if report.get("notes"):
        head += ["", "Notes:", *str(report["notes"]).splitlines()]

    def url(tail: list[str]) -> str:
        body = "\r\n".join([*head, "", *tail])
        return f"mailto:{SUPPORT_EMAIL}?subject={quote(subject, safe='')}&body={quote(body, safe='')}"

    full = url(encode_report(report).split("\n"))
    return full if len(full) <= MAX_MAILTO else url([TOO_LONG])


# -- the repair issue -------------------------------------------------------------------------------------------
def issue_id(entry) -> str:
    return f"{ISSUE_PREFIX}{entry.entry_id}"


def async_sync_issue(hass: HomeAssistant, entry, *, force: bool = False) -> None:
    """Create the repair issue when the programme applies (and not yet reported unless forced), else remove it."""
    c = entry.runtime_data
    present = families(c) if BETA_PROGRAM else {}
    if not present or (not force and entry.options.get(CONF_BETA_REPORTED) == integration_version(hass)):
        ir.async_delete_issue(hass, DOMAIN, issue_id(entry))
        return
    ir.async_create_issue(
        hass, DOMAIN, issue_id(entry),
        is_fixable=True, is_persistent=False, severity=ir.IssueSeverity.WARNING,
        translation_key="beta_test",
        translation_placeholders=placeholders(hass, entry, present),
        data={"entry_id": entry.entry_id},
        learn_more_url=DOCS_URL,
    )


def placeholders(hass: HomeAssistant, entry, present: dict[str, int] | None = None) -> dict[str, str]:
    c = entry.runtime_data
    present = present if present is not None else families(c)
    return {
        "hub": c.client.name or entry.title,
        "families": family_labels(present, hass.config.language),
        "email": SUPPORT_EMAIL,
    }


def async_remove_issue(hass: HomeAssistant, entry, *, keep_ignored: bool = False) -> None:
    if keep_ignored:
        issue = ir.async_get(hass).async_get_issue(DOMAIN, issue_id(entry))
        if issue is not None and issue.dismissed_version is not None:
            return
    ir.async_delete_issue(hass, DOMAIN, issue_id(entry))


# -- download of the report file --------------------------------------------------------------------------------
_REPORTS = f"{DOMAIN}_beta_reports"
_VIEW_DONE = f"{DOMAIN}_beta_view"


def store_report(hass: HomeAssistant, entry_id: str, report: dict[str, Any]) -> None:
    """Keep the last report built for an entry, so the file served is the one shown in the dialog."""
    hass.data.setdefault(_REPORTS, {})[entry_id] = report


def forget_report(hass: HomeAssistant, entry_id: str) -> None:
    hass.data.get(_REPORTS, {}).pop(entry_id, None)


def download_path(hass: HomeAssistant, entry_id: str) -> str | None:
    """Signed, 30 minute link to the report file; None when Home Assistant has no web server."""
    if getattr(hass, "http", None) is None or not hass.data.get(_VIEW_DONE):
        return None
    from datetime import timedelta

    from homeassistant.components.http.auth import async_sign_path

    return async_sign_path(hass, DOWNLOAD_URL.format(entry_id), timedelta(minutes=30))


class BetaReportView(HomeAssistantView):
    """The report as a JSON file download (needs a signed link or a logged-in user)."""

    url = DOWNLOAD_URL.format("{entry_id}")
    name = f"api:{DOMAIN}:beta_report"
    requires_auth = True

    async def get(self, request: web.Request, entry_id: str) -> web.Response:
        hass = request.app["hass"]
        report = hass.data.get(_REPORTS, {}).get(entry_id)
        if report is None:
            return web.Response(status=404, text="No report has been prepared for this hub.")
        return web.Response(
            body=json.dumps(report, indent=2, sort_keys=True),
            content_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{REPORT_FILE}"'},
        )


def async_setup_download(hass: HomeAssistant) -> None:
    """Register the download view once; silently nothing without a web server (tests, headless)."""
    if hass.data.get(_VIEW_DONE) or getattr(hass, "http", None) is None:
        return
    hass.http.register_view(BetaReportView())
    hass.data[_VIEW_DONE] = True
