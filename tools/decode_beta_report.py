#!/usr/bin/env python3
"""Decode a Cozify Hub beta report from a saved email or text file.

Usage:
  tools/decode_beta_report.py MAIL.txt            print the report as JSON
  cat MAIL.txt | tools/decode_beta_report.py      read from stdin
  tools/decode_beta_report.py MAIL.txt --fixture DIR
        also write each beta device as DIR/beta_<family>_<n>.json (a test fixture)

Standard library only; the decode logic mirrors custom_components/cozify_hub_dev/beta.py.
"""

from __future__ import annotations

import argparse
import base64
import email
import email.policy
import json
import re
import sys
import zlib
from pathlib import Path

BEGIN = "-----BEGIN COZIFY HUB BETA REPORT-----"
END = "-----END COZIFY HUB BETA REPORT-----"
_QUOTE_PREFIX = re.compile(r"^[>\s]+")

# Same family rules as the integration (capability -> family).
FAMILY_CAPS = {
    "cover": {"LIFT", "TILT", "SHUTTER"},
    "valve": {"VALVE"},
    "fan": {"VU", "FAN_MODE"},
    "aircon": {"AIRCON"},
    "values": {"SETPOINT_TEMPERATURE", "SETPOINT", "RW_VALUE", "PLAY_VOLUME", "REC_VOLUME", "PLAY_MUTE", "REC_MUTE",
               "VU_FN_FIREPLACE", "SIGNAL"},
}


def decode_report(text: str) -> dict:
    lines = [_QUOTE_PREFIX.sub("", ln).strip() for ln in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    try:
        start = next(i for i, ln in enumerate(lines) if ln == BEGIN)
        stop = next(i for i in range(start + 1, len(lines)) if lines[i] == END)
    except StopIteration:
        raise ValueError("no Cozify Hub beta report block found") from None
    try:
        return json.loads(zlib.decompress(base64.b64decode("".join(lines[start + 1:stop]))))
    except (ValueError, zlib.error) as err:
        raise ValueError(f"the report block is damaged: {err}") from err


def decode_message(text: str) -> dict:
    """Decode from a saved email: the plain text as it is, else the decoded text parts of a raw .eml file
    (quoted-printable and base64 transfer encodings are undone)."""
    try:
        return decode_report(text)
    except ValueError as first:
        message = email.message_from_string(text, policy=email.policy.default)
        for part in message.walk():
            if part.get_content_maintype() == "text":
                try:
                    return decode_report(part.get_content())
                except (ValueError, LookupError):
                    continue
        raise first


def device_family(device: dict) -> str:
    caps = set(device.get("capabilities") or [])
    for family, fam_caps in FAMILY_CAPS.items():
        if caps & fam_caps:
            return family
    return "other"


def write_fixtures(report: dict, directory: Path) -> list[Path]:
    """One file per beta device, named beta_<family>_<n>.json; the state is what a test fixture needs."""
    directory.mkdir(parents=True, exist_ok=True)
    counts: dict[str, int] = {}
    written = []
    for device in report.get("beta_devices") or []:
        family = device_family(device)
        counts[family] = counts.get(family, 0) + 1
        path = directory / f"beta_{family}_{counts[family]}.json"
        path.write_text(json.dumps(device, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        written.append(path)
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("file", nargs="?", help="saved email or text file (default: standard input)")
    parser.add_argument("--fixture", metavar="DIR", help="write each beta device as beta_<family>_<n>.json in DIR")
    args = parser.parse_args(argv)
    text = Path(args.file).read_text(encoding="utf-8", errors="replace") if args.file else sys.stdin.read()
    try:
        report = decode_message(text)
    except ValueError as err:
        print(f"error: {err}", file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2, sort_keys=True))
    if args.fixture:
        for path in write_fixtures(report, Path(args.fixture)):
            print(f"wrote {path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
