"""A problem report the user sends from their own mail app.

Home Assistant cannot send mail. The integration prepares a finished mail instead: the user's own
words on top, and below them the data needed to find the fault, as plain text that anyone can read.
Nothing is sent by the integration, and the user sees everything that is sent.

The format is the shared standard in docs/PROBLEM_REPORT_STANDARD.md (version 3): a mail whose whole
``mailto:`` link stays within 6000 characters, and a file with the same text but all data lines, ended by
the complete report as JSON. tools/decode_report.py reads the JSON back.
"""

from __future__ import annotations

import json
import logging
import re
import secrets
import textwrap
import time
from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any
from urllib.parse import quote

from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.const import __version__ as HA_VERSION
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.loader import async_get_loaded_integration
from homeassistant.util import dt as dt_util

from .api import token_expiry
from .const import CONF_EMAIL, CONF_HOST, CONF_INVERT_COVERS, CONF_READ_ONLY, DOMAIN
from .diagnostics import BETA_CAPS, Anonymizer

# The one switch of the feature (the standard asks for it): the menu item, the dashboard button and the
# file view. It is True, also in production.
PROBLEM_REPORT = True

SCHEMA = 3
PRODUCT = "Cozify HUB"                   # first in every subject
PRODUCT_ID = "hub"                       # "product" in the JSON
SUPPORT_EMAIL = "support@cozify.fi"
SUBJECT_WORD = "HomeAssistant"           # in every subject: how support finds these reports
MAILTO_MAX = 6000                        # longer links are cut by some mail apps; measured percent-encoded
LINK_VALID = timedelta(minutes=30)
FILES_KEPT = 5
LOG_LINES = 40
LOG_SHORT = 200                          # a log line in the mail is cut to about this

AREAS = ("devices", "new_device", "rules", "scenes", "values", "connection", "dashboard", "other")
AREA_EN = {"devices": "devices", "new_device": "new device type", "rules": "rules", "scenes": "scenes",
           "values": "wrong values", "connection": "connection", "dashboard": "dashboard", "other": "other"}
WHENS = {"hour": 3600, "today": None, "day": 86400, "week": 7 * 86400}
WHEN_EN = {"hour": "within the last hour", "today": "today", "day": "within the last 24 hours",
           "week": "within the last week"}

# Areas where the devices of the families built from the API documentation (curtains, valves, ventilation,
# air conditioners, setpoints) matter most: their raw state and mode_capabilities are reported, and they come first.
FAMILY_AREAS = ("devices", "new_device")
# Areas where the other devices are listed in the mail too.
ALL_DEVICE_AREAS = ("devices", "values", "other")

DATA_HEAD = "Data the integration collected:"

_STORE = f"{DOMAIN}_report"

# --- never in the block ------------------------------------------------------------------------
# Keys of a device state that say who or where the user is are dropped.
_PRIVATE_KEY = re.compile(r"mac(?!hine)|serial|ssid|wifi|host|token|e-?mail|passw|secret|ipaddr|ip_addr|ipv4|address|"
                          r"^ip$|cozify_?uuid|hub_?key", re.IGNORECASE)
_SCRUB_TEXT = (                          # in free text only: a firmware version looks like an address
    (re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"), "<ip>"),
)
_SCRUB = (
    (re.compile(r"\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b"), "<mac>"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "<mail>"),
    (re.compile(r"\beyJ[\w-]+\.[\w-]+\.[\w-]*"), "<token>"),
    (re.compile(r"\b(?:sensor|binary_sensor|switch|light|climate|cover|fan|valve|scene|button|number|select|event|"
                r"update|text|water_heater|lock|siren)\.[a-z0-9_]+\b"), "<entity>"),
    (re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"), "<id>"),
    (re.compile(r"\b[0-9a-f]{32}\b"), "<id>"),
)


def scrub(text: str, free: bool = False) -> str:
    for pattern, word in (*(_SCRUB_TEXT if free else ()), *_SCRUB):
        text = pattern.sub(word, text)
    return text


class Cleaner:
    """Takes everything private out of a text or a structure before it goes in the block.

    Known private values of this hub (its id, address, tokens, mail address and name) are replaced
    exactly; names of rooms and the hub always, and of devices, rules and scenes when the user
    turned names off, by the Anonymizer of the diagnostics; the rest by patterns.
    """

    def __init__(self, c, entry, names: bool) -> None:
        self.anon = Anonymizer(c, keep={"devices", "scenes", "rules"} if names else set())
        client = getattr(c, "client", None)
        secrets_ = {getattr(client, "hub_key", None), getattr(client, "cloud_token", None),
                    getattr(client, "host", None), getattr(client, "hub_id", None), entry.title,
                    entry.data.get(CONF_EMAIL), entry.data.get(CONF_HOST), entry.options.get(CONF_HOST),
                    *(entry.data.get(k) for k in ("hub_id", "hub_key", "cloud_token", "hub_name", "client_id"))}
        # Short values would damage ordinary words; the patterns catch what they can.
        self._secrets = sorted((s for s in secrets_ if isinstance(s, str) and len(s) >= 6), key=len, reverse=True)

    def text(self, value: str, free: bool = False) -> str:
        for secret in self._secrets:
            value = value.replace(secret, "<private>")
        return scrub(self.anon.scrub(value), free)

    def label(self, value: str) -> str:
        """A name the user gave a device, rule or scene: reported as it is (unless names are off, then it is
        numbered and never gets here), but with private values and patterns taken out."""
        for secret in self._secrets:
            value = value.replace(secret, "<private>")
        return scrub(value)

    def deep(self, value: Any, free: bool = False) -> Any:
        if isinstance(value, str):
            return self.text(value, free)
        if isinstance(value, Mapping):
            return {k: self.deep(v, free) for k, v in value.items()
                    if not (isinstance(k, str) and _PRIVATE_KEY.search(k))}
        if isinstance(value, (list, tuple, set)):
            return [self.deep(v, free) for v in value]
        return value


# --- the integration's own warnings and errors -------------------------------------------------
class _Log(logging.Handler):
    """The integration's own warnings and errors since start (the newest 40)."""

    def __init__(self) -> None:
        super().__init__(logging.WARNING)
        self.lines: deque[str] = deque(maxlen=LOG_LINES)

    def emit(self, record: logging.LogRecord) -> None:
        try:
            when = dt_util.utc_from_timestamp(record.created).strftime("%m-%d %H:%M:%S")
            self.lines.append(f"{when} {record.levelname} {record.name.rsplit('.', 1)[-1]}: "
                              f"{record.getMessage()[:300]}")
        except Exception:  # noqa: BLE001 - a log line must never break anything
            pass


def _store(hass: HomeAssistant) -> dict[str, Any]:
    return hass.data.setdefault(_STORE, {"files": {}, "view": False})


def async_setup_report(hass: HomeAssistant, wanted: bool = True) -> None:
    """Once per Home Assistant: keep the warnings, and serve the report file."""
    store = _store(hass)
    if not wanted or "log" in store:
        return
    store["log"] = handler = _Log()
    logging.getLogger(f"custom_components.{DOMAIN}").addHandler(handler)
    _serve(hass)


def _serve(hass: HomeAssistant) -> bool:
    """Register the file view once the web server is there (it may start after this integration)."""
    store = _store(hass)
    if not store["view"] and getattr(hass, "http", None) is not None:
        hass.http.register_view(ReportView())
        store["view"] = True
    return store["view"]


class ReportView(HomeAssistantView):
    """The report as a file, behind a signed link that works for half an hour."""

    url = f"/api/{DOMAIN}/report/{{token}}"
    name = f"api:{DOMAIN}:report"
    requires_auth = True

    async def get(self, request: web.Request, token: str) -> web.Response:
        files = _store(request.app["hass"])["files"]
        now = time.monotonic()
        for stale in [t for t, (until, _, _) in files.items() if until < now]:
            files.pop(stale)
        got = files.get(token)
        if got is None:
            return web.Response(status=404, text="This report is no longer kept. Make a new one.")
        _, filename, text = got
        return web.Response(text=text, content_type="text/plain", charset="utf-8",
                            headers={"Content-Disposition": f'attachment; filename="{filename}"'})


# --- subject, envelope and the text of the mail and the file ------------------------------------
def mailto(subject: str, body: str) -> str:
    return f"mailto:{SUPPORT_EMAIL}?subject={quote(subject, safe='')}&body={quote(body, safe='')}"


def subject_for(area_en: str, version: str) -> str:
    return f"{PRODUCT} {SUBJECT_WORD}: {area_en} ({version})"


def integration_info(hass: HomeAssistant) -> dict[str, str]:
    integration = async_get_loaded_integration(hass, DOMAIN)
    return {"domain": DOMAIN, "name": integration.name, "version": str(integration.version)}


def envelope(hass: HomeAssistant, area: str, when: str | None, names: bool, text: str) -> dict[str, Any]:
    """Everything of a report but its ``data``."""
    return {
        "schema": SCHEMA, "product": PRODUCT_ID, "kind": "problem",
        "integration": integration_info(hass),
        "ha": {"version": HA_VERSION, "language": hass.config.language,
               "time_zone": hass.config.time_zone, "currency": hass.config.currency},
        "report": {"area": area, "when": when, "made": dt_util.utcnow().isoformat(timespec="seconds"),
                   "names": names, "text": text},
    }


def mail_head(info: Mapping[str, str], hass: HomeAssistant, area_en: str, when_en: str, text: str,
              hub_id: str | None = None) -> str:
    """The top of the body: version line (with the hub id, so that support can find the hub), what, when and
    the user's own words (unchanged)."""
    hub = f" · Hub ID {hub_id}" if hub_id else ""
    return (f"{info['name']} {info['version']} · Home Assistant {HA_VERSION} · {hass.config.language}{hub}\n"
            f"Problem: {area_en}\nWhen: {when_en}\n\nWhat happened:\n{text.strip() or '-'}\n")


@dataclass
class Unit:
    """One or more lines of data that go into the mail together or not at all."""

    kind: str                    # what is counted when it is left out: other, devices, log, rules, scenes
    lines: list[str]
    relevant: bool = True        # False: only in the file (the mail does not need it for this area)


# What the line "Not included in this mail" calls each kind (singular, plural).
_LEFT_WORDS = {"devices": ("more device", "more devices"), "log": ("log line", "log lines"),
               "rules": ("rule", "rules"), "scenes": ("scene", "scenes"),
               "other": ("other data line", "other data lines")}


def _count_word(kind: str, n: int) -> str:
    one, many = _LEFT_WORDS[kind]
    return f"{n} {one if n == 1 else many}"


def not_included_line(left: Mapping[str, int]) -> str:
    parts = [_count_word(k, left[k]) for k in _LEFT_WORDS if left.get(k)]
    return f"Not included in this mail: {', '.join(parts)} (they are in the report file)."


def _value(value: Any) -> str:
    """A value on one line: words as they are, anything with spaces or punctuation quoted, structures compact."""
    if isinstance(value, str):
        return value if value and not re.search(r"[\s,=\"]", value) else json.dumps(value, ensure_ascii=False)
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str)


def _pairs(values: Mapping[str, Any], skip: tuple[str, ...] = ()) -> str:
    return " ".join(f"{k}={_value(v)}" for k, v in values.items() if k not in skip)


def _device_what(dev: Mapping[str, Any]) -> str:
    made = " ".join(str(x) for x in (dev.get("manufacturer"), dev.get("model")) if x)
    return ", ".join(str(x) for x in (dev.get("type"), made) if x)


def _name(thing: Mapping[str, Any]) -> str:
    return str(thing.get("name") or "(no name)")


def _short(line: str, limit: int = LOG_SHORT) -> str:
    line = " ".join(line.split())
    return line if len(line) <= limit else line[:limit - 1].rstrip() + "…"


def _ago(seconds: int) -> str:
    if seconds < 120:
        return f"{seconds} seconds ago"
    return f"{round(seconds / 60)} minutes ago" if seconds < 7200 else f"{round(seconds / 3600)} hours ago"


MAIL_LOG_FIRST = 5  # newest log lines shown before the device lists


def data_units(data: Mapping[str, Any], area: str) -> list[Unit]:
    """The data of a report as lines, in the order of importance: what the mail takes from the top."""
    units: list[Unit] = []

    def one(text: str) -> None:
        units.append(Unit("other", [text]))

    def listing(kind: str, header: str, items: list[str], relevant: bool | list[bool] = True) -> None:
        for n, item in enumerate(items):
            rel = relevant[n] if isinstance(relevant, list) else relevant
            units.append(Unit(kind, ([header] if n == 0 else []) + [f"  {item}"], rel))

    one(f"Hub ID: {data.get('hub_id') or 'unknown'}")
    one(f"Hub firmware: {data.get('hub_firmware') or 'unknown'}")
    one(f"Connection: {data.get('connection') or 'unknown'}")
    one(f"Access: {data.get('access')}")
    seconds = data.get("last_poll_seconds_ago")
    one(f"Last poll: {'never' if seconds is None else _ago(seconds)}")
    one(f"Last poll error: {data.get('last_poll_error') or 'none'}")
    for key, label in (("hub_key_days_left", "Hub key days left"), ("cloud_token_days_left", "Cloud token days left")):
        if data.get(key) is not None:
            one(f"{label}: {data[key]}")
    one("Counts: " + ", ".join(f"{k} {v}" for k, v in (data.get("counts") or {}).items()))
    options = {"invert_covers": bool(data.get("invert_covers")), **(data.get("options") or {})}
    one("Options: " + _pairs(options))
    one("Open issues: " + (", ".join(data.get("issues") or []) or "none"))
    devices = list(data.get("devices") or [])
    dead = [d for d in devices if not d.get("reachable", True)]
    alive = [d for d in devices if d.get("reachable", True)]
    if devices and not dead:
        one("Devices that do not answer: none")
    listing("devices", "Devices that do not answer:", [
        f"{_name(d)} ({_device_what(d)}), last seen {d.get('last_seen') or 'never'}" for d in dead])
    # The newest few warnings come early; the rest of the log goes last, so that a long log
    # cannot push the devices out of the mail.
    log = [_short(line) for line in reversed(list(data.get("log") or []))]
    if log:
        listing("log", "Warnings and errors (newest first):", log[:MAIL_LOG_FIRST])
    else:
        one("Warnings and errors: none")
    family = [bool(set(d.get("capabilities") or ()) & BETA_CAPS) for d in alive]
    order = sorted(range(len(alive)), key=lambda i: not family[i]) if area in FAMILY_AREAS else range(len(alive))
    shown = [alive[i] for i in order]
    lines = []
    for dev in shown:
        extra = {"mode_capabilities": dev["mode_capabilities"]} if "mode_capabilities" in dev else {}
        state = _pairs({**(dev.get("state") or {}), **extra}, skip=("reachable", "lastSeen"))
        lines.append(f"{_name(dev)} ({_device_what(dev)})" + (f": {state}" if state else ""))
    wanted = [area in ALL_DEVICE_AREAS or (area == "new_device" and family[i]) for i in order]
    listing("devices", "Devices:", lines, wanted)
    listing("rules", "Rules:", [
        f"{_name(r)} ({r.get('type')}, {'on' if r.get('on') else 'off'})" for r in data.get("rules") or []])
    listing("scenes", "Scenes:", [_name(s) for s in data.get("scenes") or []])
    listing("log", "Older warnings and errors:", log[MAIL_LOG_FIRST:])
    return units


def _cost(text: str) -> int:
    """The length of a text in a mailto link."""
    return len(quote(text, safe=""))


def mail_text(head: str, units: list[Unit]) -> str:
    lines = [line for unit in units for line in unit.lines]
    return head + (f"\n{DATA_HEAD}\n" + "\n".join(lines) + "\n" if lines else "")


def fit_mail(subject: str, head: str, units: list[Unit]) -> tuple[str, dict[str, int]]:
    """The body of the mail and what was left out of it (by kind).

    Units are added in the order of importance and the first that would not fit ends the list; then one
    line says what was left out. The user's own words (in ``head``) are never shortened.
    """
    left: dict[str, int] = {}
    for unit in units:
        if not unit.relevant:
            left[unit.kind] = left.get(unit.kind, 0) + 1
    frame = len(mailto(subject, ""))

    def body_for(count: int) -> tuple[str, dict[str, int]]:
        out = dict(left)
        for unit in units[count:]:
            if unit.relevant:
                out[unit.kind] = out.get(unit.kind, 0) + 1
        taken = [u for u in units[:count] if u.relevant]
        text = mail_text(head, taken)
        return (text + f"\n{not_included_line(out)}\n" if out else text), out

    everything, out = body_for(len(units))
    if frame + _cost(everything) <= MAILTO_MAX:
        return everything, out
    # The line about what is left out takes room too: reserve it for the worst case.
    totals: dict[str, int] = {}
    for unit in units:
        totals[unit.kind] = totals.get(unit.kind, 0) + 1
    room = MAILTO_MAX - frame - _cost(head) - _cost(f"\n{not_included_line(totals)}\n") - _cost(f"\n{DATA_HEAD}\n")
    count, used = 0, 0
    for index, unit in enumerate(units):
        if not unit.relevant:
            continue
        used += _cost("\n".join(unit.lines) + "\n")
        if used > room:
            break
        count = index + 1
    return body_for(count)


def assemble(hass: HomeAssistant, *, subject: str, head: str, report: dict[str, Any],
             units: list[Unit]) -> dict[str, Any]:
    """The mail and the file for one report.

    Returns {subject, body, mailto, fits, left_out, file_url, report}.
    """
    body, left = fit_mail(subject, head, units)
    link = mailto(subject, body)
    complete = textwrap.indent(json.dumps(report, indent=2, ensure_ascii=False, default=str), "  ")
    file_text = (f"Subject: {subject}\nTo: {SUPPORT_EMAIL}\n\n{mail_text(head, units)}\n"
                 f"Complete data:\n{complete}\n")
    token = secrets.token_urlsafe(16)
    files = _store(hass)["files"]
    while len(files) >= FILES_KEPT:
        files.pop(next(iter(files)))
    filename = f"cozify-hub-report-{dt_util.now().strftime('%Y%m%d-%H%M')}.txt"
    files[token] = (time.monotonic() + LINK_VALID.total_seconds(), filename, file_text)
    file_url = ""
    if _serve(hass):
        from homeassistant.components.http.auth import async_sign_path

        file_url = async_sign_path(hass, ReportView.url.format(token=token), LINK_VALID)
    return {"subject": subject, "body": body, "mailto": link, "fits": len(link) <= MAILTO_MAX,
            "left_out": left, "file_url": file_url, "report": report, "file_text": file_text}


def log_lines(hass: HomeAssistant, cleaner: Cleaner) -> list[str]:
    handler = _store(hass).get("log")
    return [cleaner.text(line, free=True) for line in (handler.lines if handler else ())]


def open_issues(hass: HomeAssistant) -> list[str]:
    """The kinds (translation keys) of this integration's open repair issues."""
    return sorted({i.translation_key or i.issue_id.split("_")[0]
                   for (domain, _), i in ir.async_get(hass).issues.items() if domain == DOMAIN and i.active})


# --- what goes into the problem report --------------------------------------------------------
def _runtime(entry):
    """The coordinator, or a stand-in with nothing in it while the hub is not connected."""
    c = getattr(entry, "runtime_data", None)
    if c is not None:
        return c
    return SimpleNamespace(devices={}, rooms={}, scenes={}, rules={}, client=SimpleNamespace(name=None))


_LEGACY_OPTIONS = ("beta_reported",)   # stored by versions 0.5.8 to 0.6.0, ignored since


def _options(options: Mapping[str, Any]) -> dict[str, Any]:
    """The options: what is on or off as it is, lists as counts, addresses and the like as "set"."""
    out: dict[str, Any] = {}
    for key, value in dict(options).items():
        if key == CONF_INVERT_COVERS or key in _LEGACY_OPTIONS:
            continue                    # the first is reported as its own key; the others are no longer used
        if isinstance(value, (list, tuple, set, dict)):
            out[key] = len(value)
        elif isinstance(value, (bool, int, float)):
            out[key] = value
        else:
            out[key] = "set" if value else "not set"
    return out


def _days_left(token: str | None) -> int | None:
    exp = token_expiry(token or "")
    return None if exp is None else round((exp - time.time()) / 86400)


def _iso(ms: Any) -> str | None:
    try:
        return datetime.fromtimestamp(float(ms) / 1000, UTC).isoformat(timespec="seconds")
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _numbered(store: Mapping[str, Any], word: str, names: bool, name_of) -> dict[str, str | None]:
    """The name each thing is reported under: its own, or "device 1", "device 2" by sorted hub id."""
    return {key: name_of(store[key]) if names else f"{word} {n}" for n, key in enumerate(sorted(store), 1)}


def problem_data(hass: HomeAssistant, entry, names: bool, area: str) -> dict[str, Any]:
    """The ``data`` of a problem report: everything, named by what things are (never by entity id)."""
    c = _runtime(entry)
    clean = Cleaner(c, entry, names)
    client = c.client
    loaded = getattr(entry, "runtime_data", None) is not None
    dev_names = _numbered(c.devices, "device", names, lambda d: d.get("name"))
    rule_names = _numbered(c.rules, "rule", names, lambda r: (r.get("config") or {}).get("name"))
    scene_names = _numbered(c.scenes, "scene", names, lambda s: s.get("name"))
    devices = []
    for dev_id in sorted(c.devices):
        dev = c.devices[dev_id]
        state = dev.get("state") or {}
        caps = sorted((dev.get("capabilities") or {}).get("values", []))
        out = {
            "name": clean.label(dev_names[dev_id]) if dev_names[dev_id] else None,
            "type": dev.get("type"), "manufacturer": dev.get("manufacturer"), "model": dev.get("model"),
            "capabilities": caps,
            "reachable": bool(state.get("reachable", True)),
            "last_seen": _iso(state.get("lastSeen")),
            "state": clean.deep(state, free=True),
        }
        if area in FAMILY_AREAS and set(caps) & BETA_CAPS and dev.get("mode_capabilities") is not None:
            out["mode_capabilities"] = clean.deep(dev["mode_capabilities"], free=True)
        devices.append(out)
    rules = [{"name": clean.label(rule_names[k]) if rule_names[k] else None,
              "type": (c.rules[k].get("config") or {}).get("configType"), "on": bool(c.rules[k].get("is_on"))}
             for k in sorted(c.rules)]
    scenes = [{"name": clean.label(scene_names[k]) if scene_names[k] else None} for k in sorted(c.scenes)]
    now = time.time()
    last_ok = getattr(c, "last_poll_ok", None)
    failed = loaded and not getattr(c, "last_update_success", True)
    error = getattr(c, "last_exception", None) if failed else None
    return {
        "loaded": loaded,
        "hub_id": getattr(client, "hub_id", None) or entry.data.get("hub_id"),   # on purpose: support finds the hub by it
        "hub_firmware": client.version if loaded else None,
        "connection": ("local" if client.is_local else "cloud") if loaded else None,
        "access": "read-only" if entry.options.get(CONF_READ_ONLY, entry.data.get(CONF_READ_ONLY, False)) else "full",
        "counts": {"devices": len(c.devices), "rules": len(c.rules), "scenes": len(c.scenes), "rooms": len(c.rooms)},
        "hub_key_days_left": _days_left(getattr(client, "hub_key", None)),
        "cloud_token_days_left": _days_left(getattr(client, "cloud_token", None)),
        "invert_covers": bool(entry.options.get(CONF_INVERT_COVERS, False)),
        "options": _options(entry.options),
        "last_poll_seconds_ago": None if last_ok is None else max(0, round(now - last_ok)),
        "last_poll_error": clean.text(str(error)[:300], free=True) if error else None,
        "issues": open_issues(hass),
        "log": log_lines(hass, clean),
        "devices": devices, "rules": rules, "scenes": scenes,
    }


async def async_build(hass: HomeAssistant, entry, area: str, when: str, text: str, names: bool) -> dict[str, Any]:
    """The mail and the file for one problem report.

    Returns {subject, body, mailto, fits, left_out, file_url, report, file_text}.
    """
    clean = Cleaner(_runtime(entry), entry, names)
    base = envelope(hass, area, when, names, clean.text(text, free=True))
    base["data"] = problem_data(hass, entry, names, area)
    area_en = AREA_EN.get(area, area)
    info = base["integration"]
    return assemble(
        hass, subject=subject_for(area_en, info["version"]),
        head=mail_head(info, hass, area_en, WHEN_EN.get(when, when), text, base["data"].get("hub_id")),
        report=base, units=data_units(base["data"], area))
