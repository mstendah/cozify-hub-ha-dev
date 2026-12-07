"""A problem report the user sends from their own mail app.

Home Assistant cannot send mail. The integration prepares a finished mail instead: the user's own
words on top, and last a block with the data needed to find the fault. Nothing is sent by the
integration, and the user sees everything that is sent.

The format is the shared standard in docs/PROBLEM_REPORT_STANDARD.md (the same for Cozify HAN), so
that support finds both products' reports the same way and one tool (tools/decode_report.py)
decodes them. The beta test report (beta.py) uses the encoding, mail and file code in this module
with ``kind: "beta"``.
"""

from __future__ import annotations

import base64
import json
import logging
import re
import secrets
import time
import zlib
from collections import deque
from collections.abc import Mapping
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
from .diagnostics import Anonymizer

# The one switch of the feature (the standard asks for it): the menu item, the dashboard button and the
# file view. It is True, also in production. It is independent of beta.BETA_PROGRAM.
PROBLEM_REPORT = True

SCHEMA = 1
PRODUCT = "Cozify HUB"                   # first in every subject
PRODUCT_ID = "hub"                       # "product" in the JSON
SUPPORT_EMAIL = "support@cozify.fi"
SUBJECT_WORD = "HomeAssistant"           # in every subject: how support finds these reports
BEGIN = "-----BEGIN COZIFY HOMEASSISTANT REPORT-----"
END = "-----END COZIFY HOMEASSISTANT REPORT-----"
MAILTO_MAX = 6000                        # longer links are cut by some mail apps
LINK_VALID = timedelta(minutes=30)
FILES_KEPT = 5
LOG_LINES = 40

AREAS = ("devices", "rules", "scenes", "values", "connection", "dashboard", "other")
AREA_EN = {"devices": "devices", "rules": "rules", "scenes": "scenes", "values": "wrong values",
           "connection": "connection", "dashboard": "dashboard", "other": "other"}
WHENS = {"hour": 3600, "today": None, "day": 86400, "week": 7 * 86400}
WHEN_EN = {"hour": "within the last hour", "today": "today", "day": "within the last 24 hours",
           "week": "within the last week"}

KEEP_TEXT = "The block below is the data the integration collected. Please leave it as it is."
# What the mail says when even the smallest block does not fit: the standard's sentence.
NO_FIT_TEXT = "The data did not fit in this mail. Please attach the report file you downloaded from the same page"

# Names of the rungs of the mail size ladder, from the most to the least data.
RUNGS = ("full", "without_state", "unreachable_only", "no_devices")
DEVICES_INCLUDED = {"full": "all", "without_state": "without_state", "unreachable_only": "unreachable_only",
                    "no_devices": "none"}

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


# --- encoding, mail and file: shared with the beta test report -----------------------------------
def encode(report: dict[str, Any]) -> str:
    raw = base64.b64encode(zlib.compress(json.dumps(report, ensure_ascii=False, separators=(",", ":"),
                                                    default=str).encode("utf-8"), 9)).decode("ascii")
    return "\n".join([BEGIN, *(raw[i:i + 76] for i in range(0, len(raw), 76)), END])


def decode(text: str) -> dict[str, Any]:
    """The report in a saved mail or file, also when the mail app quoted it ("> ") or used CRLF."""
    lines = [re.sub(r"^[>\s]+", "", ln).strip() for ln in text.replace("\r", "").split("\n")]
    start, end = lines.index(BEGIN), lines.index(END)
    return json.loads(zlib.decompress(base64.b64decode("".join(lines[start + 1:end]))).decode("utf-8"))


def mailto(subject: str, body: str) -> str:
    return f"mailto:{SUPPORT_EMAIL}?subject={quote(subject, safe='')}&body={quote(body, safe='')}"


def subject_for(area_en: str, version: str) -> str:
    return f"{PRODUCT} {SUBJECT_WORD}: {area_en} ({version})"


def integration_info(hass: HomeAssistant) -> dict[str, str]:
    integration = async_get_loaded_integration(hass, DOMAIN)
    return {"domain": DOMAIN, "name": integration.name, "version": str(integration.version)}


def envelope(hass: HomeAssistant, kind: str, area: str, when: str | None, names: bool, text: str) -> dict[str, Any]:
    """Everything of a report but its ``data``."""
    return {
        "schema": SCHEMA, "product": PRODUCT_ID, "kind": kind,
        "integration": integration_info(hass),
        "ha": {"version": HA_VERSION, "language": hass.config.language,
               "time_zone": hass.config.time_zone, "currency": hass.config.currency},
        "report": {"area": area, "when": when, "made": dt_util.utcnow().isoformat(timespec="seconds"),
                   "names": names, "text": text},
    }


def mail_head(info: Mapping[str, str], hass: HomeAssistant, area_en: str, when_en: str, text: str) -> str:
    """The top of the body: version line, what, when and the user's own words (unchanged)."""
    return (f"{info['name']} {info['version']} · Home Assistant {HA_VERSION} · {hass.config.language}\n"
            f"Problem: {area_en}\nWhen: {when_en}\n\nWhat happened:\n{text.strip() or '-'}\n")


def assemble(hass: HomeAssistant, *, subject: str, head: str, base: dict[str, Any],
             variants: list[tuple[str, dict[str, Any]]], file_kind: str, extra: str = "") -> dict[str, Any]:
    """The mail and the file for one report.

    ``variants`` are the ``data`` of the report from the most to the least detailed; the mail gets the
    first whose whole mailto link fits in MAILTO_MAX, the file always the first. ``extra`` is readable
    text for support between the user's words and the block; it stays when the block is left out.

    Returns {subject, body, mailto, fits, file_url, report, rung, sizes}.
    """
    keep = f"\n{KEEP_TEXT}\n\n"
    attach = f"\n{NO_FIT_TEXT} (cozify-hub-{file_kind}-....txt).\n"
    readable = head + (f"\n{extra}\n" if extra else "")
    full = {**base, "data": variants[0][1]}
    file_text = readable + keep + encode(full) + "\n"
    body, fits, rung, sizes = readable + attach, False, "none", []
    for name, data in variants:
        candidate = readable + keep + encode({**base, "data": data}) + "\n"
        sizes.append(len(mailto(subject, candidate)))
        if not fits and sizes[-1] <= MAILTO_MAX:
            body, fits, rung = candidate, True, name
    token = secrets.token_urlsafe(16)
    files = _store(hass)["files"]
    while len(files) >= FILES_KEPT:
        files.pop(next(iter(files)))
    filename = f"cozify-hub-{file_kind}-{dt_util.now().strftime('%Y%m%d-%H%M')}.txt"
    files[token] = (time.monotonic() + LINK_VALID.total_seconds(), filename,
                    f"Subject: {subject}\nTo: {SUPPORT_EMAIL}\n\n{file_text}")
    file_url = ""
    if _serve(hass):
        from homeassistant.components.http.auth import async_sign_path

        file_url = async_sign_path(hass, ReportView.url.format(token=token), LINK_VALID)
    return {"subject": subject, "body": body, "mailto": mailto(subject, body), "fits": fits,
            "file_url": file_url, "report": full, "rung": rung, "sizes": sizes}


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


def _options(options: Mapping[str, Any]) -> dict[str, Any]:
    """The options: what is on or off as it is, lists as counts, addresses and the like as "set"."""
    out: dict[str, Any] = {}
    for key, value in dict(options).items():
        if key == CONF_INVERT_COVERS:
            continue                    # reported as its own key
        if isinstance(value, (list, tuple, set, dict)):
            out[key] = len(value)
        elif isinstance(value, (bool, int, float)):
            out[key] = value
        elif key == "beta_reported":
            out[key] = str(value)[:20]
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


def problem_variants(hass: HomeAssistant, entry, names: bool) -> list[tuple[str, dict[str, Any]]]:
    """The ``data`` of a problem report in the sizes the mail size ladder tries (the first has all)."""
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
        devices.append({
            "name": clean.label(dev_names[dev_id]) if dev_names[dev_id] else None,
            "type": dev.get("type"), "manufacturer": dev.get("manufacturer"), "model": dev.get("model"),
            "capabilities": sorted((dev.get("capabilities") or {}).get("values", [])),
            "reachable": bool(state.get("reachable", True)),
            "last_seen": _iso(state.get("lastSeen")),
            "state": clean.deep(state, free=True),
        })
    rules = [{"name": clean.label(rule_names[k]) if rule_names[k] else None,
              "type": (c.rules[k].get("config") or {}).get("configType"), "on": bool(c.rules[k].get("is_on"))}
             for k in sorted(c.rules)]
    scenes = [{"name": clean.label(scene_names[k]) if scene_names[k] else None} for k in sorted(c.scenes)]
    now = time.time()
    last_ok = getattr(c, "last_poll_ok", None)
    failed = loaded and not getattr(c, "last_update_success", True)
    error = getattr(c, "last_exception", None) if failed else None
    data: dict[str, Any] = {
        "loaded": loaded,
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
    }
    types: dict[str, int] = {}
    for dev in devices:
        types[str(dev["type"])] = types.get(str(dev["type"]), 0) + 1
    tail = {"rules": rules, "scenes": scenes}
    no_state = [{k: v for k, v in d.items() if k != "state"} for d in devices]
    return [
        ("full", {**data, "devices_included": "all", "devices": devices, **tail}),
        ("without_state", {**data, "devices_included": "without_state", "devices": no_state, **tail}),
        ("unreachable_only", {**data, "devices_included": "unreachable_only", "device_types": types,
                              "devices": [d for d in no_state if not d["reachable"]], **tail}),
        ("no_devices", {**data, "devices_included": "none", **tail}),
    ]


async def async_build(hass: HomeAssistant, entry, area: str, when: str, text: str, names: bool) -> dict[str, Any]:
    """The mail and the file for one problem report: {subject, body, mailto, file_url, fits, report, rung, sizes}."""
    clean = Cleaner(_runtime(entry), entry, names)
    base = envelope(hass, "problem", area, when, names, clean.text(text, free=True))
    area_en = AREA_EN.get(area, area)
    info = base["integration"]
    return assemble(
        hass, subject=subject_for(area_en, info["version"]),
        head=mail_head(info, hass, area_en, WHEN_EN.get(when, when), text),
        base=base, variants=problem_variants(hass, entry, names), file_kind="report")
