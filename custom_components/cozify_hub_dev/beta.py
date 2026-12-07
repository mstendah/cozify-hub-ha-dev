"""Beta testing programme: a guided check of the device families built from the API documentation.

The tester answers a few questions in a repair flow and gets a ready-made email to support. Home Assistant cannot
send email, so the tester's own mail app does; nothing is ever sent automatically. The report is anonymous (no
names, ids, tokens, address or email). It is a report of the shared problem report standard
(docs/PROBLEM_REPORT_STANDARD.md) with ``kind: "beta"``: the same mail, block and file as a problem report
(report.py), and ``tools/decode_report.py`` turns the block back into JSON.
"""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.loader import async_get_loaded_integration

from . import controls, report
from .const import CONF_BETA_REPORTED, CONF_INVERT_COVERS, DOMAIN
from .diagnostics import Anonymizer, anonymous_beta_devices
from .report import SUPPORT_EMAIL

# One switch to turn the whole programme off (no repair issue, no button) for a production build.
BETA_PROGRAM = True
ISSUE_PREFIX = "beta_test_"
DOCS_URL = "https://github.com/mstendah/cozify-hub-ha-dev/blob/main/docs/BETA_TESTING.md"
AREA = "beta test"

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
    """The anonymous report (kind "beta"). Contains no name, id, token, address or email."""
    c = entry.runtime_data
    clean = report.Cleaner(c, entry, names=False)
    made = report.envelope(hass, "beta", "beta", None, False, clean.text((notes or "").strip(), free=True))
    made["data"] = {
        "hub_firmware": c.client.version,
        "invert_covers": bool(entry.options.get(CONF_INVERT_COVERS, False)),
        "families": families(c),
        "answers": answers or {},
        "beta_devices": clean.deep(anonymous_beta_devices(c, Anonymizer(c)), free=True),
        "issues": report.open_issues(hass),
        "log": report.log_lines(hass, clean),
    }
    return made


def _answer_lines(data: dict[str, Any]) -> list[str]:
    lines = []
    for fam, qs in (data.get("answers") or {}).items():
        lines.append(f"{fam}:")
        for key, answer in qs.items():
            lines.append(f"  {QUESTION_TEXT.get(fam, {}).get(key, key)} {answer}")
    return lines


def build_mail(hass: HomeAssistant, entry, answers: dict[str, dict[str, str]] | None = None,
               notes: str = "") -> dict[str, Any]:
    """The mail and the file for the beta report: the same as for a problem report (report.assemble)."""
    made = build_report(hass, entry, answers, notes)
    data, info = made["data"], made["integration"]
    summary = [
        f"Hub firmware: {data['hub_firmware']}",
        f"Reverse curtain positions: {'yes' if data['invert_covers'] else 'no'}",
        "Devices: " + ", ".join(f"{k} {v}" for k, v in data["families"].items()),
        "", "Answers:", *_answer_lines(data),
    ]
    return report.assemble(
        hass, subject=report.subject_for(AREA, info["version"]),
        head=report.mail_head(info, hass, AREA, "-", notes),
        base={k: v for k, v in made.items() if k != "data"}, variants=[("full", data)], file_kind="beta",
        extra="\n".join(summary))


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
