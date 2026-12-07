#!/usr/bin/env python3
"""Read the complete data of a Cozify HomeAssistant problem report from a saved mail or report file.

    python tools/decode_report.py report.txt                 # print the report as JSON
    python tools/decode_report.py report.txt -o report.json  # save it
    python tools/decode_report.py report.txt --fixture tests/fixtures/report_dishwasher.json

Since version 3 of the report standard (docs/PROBLEM_REPORT_STANDARD.md) a report is plain text. The
report file ends with the line "Complete data:" followed by the whole report as indented JSON. This tool
finds it, also when the file was forwarded as quoted text ("> " in front of every line) or has CRLF line
ends. Reports of versions 1 and 2 have a packed block between BEGIN and END lines instead; that is read too.
Needs only Python, nothing from Home Assistant.
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import sys
import zlib

BEGIN = "-----BEGIN COZIFY HOMEASSISTANT REPORT-----"
END = "-----END COZIFY HOMEASSISTANT REPORT-----"
MARK = "Complete data:"
NOT_FOUND = "No report data found. If the mail says some data was not included, use the report file instead."


def _lines(text: str) -> list[str]:
    """The lines of a text without quote marks (">"), indentation and line ends."""
    return [re.sub(r"^[>\s]+", "", ln).strip() for ln in text.replace("\r", "").split("\n")]


def decode_json(lines: list[str]) -> dict | None:
    """The JSON after the last "Complete data:" line (the user's own words cannot come after it)."""
    for index in range(len(lines) - 1, -1, -1):
        if lines[index] == MARK:
            try:
                value, _ = json.JSONDecoder().raw_decode("\n".join(lines[index + 1:]).lstrip())
            except ValueError:
                continue
            if isinstance(value, dict):
                return value
    return None


def decode_packed(lines: list[str]) -> dict | None:
    """A report of version 1 or 2: base64 of zlib-compressed JSON between the BEGIN and END lines."""
    if BEGIN not in lines or END not in lines:
        return None
    start, end = lines.index(BEGIN), lines.index(END)
    return json.loads(zlib.decompress(base64.b64decode("".join(lines[start + 1:end]))).decode("utf-8"))


def decode(text: str) -> dict:
    lines = _lines(text)
    found = decode_json(lines) or decode_packed(lines)
    if found is None:
        raise SystemExit(NOT_FOUND)
    return found


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("file", help="saved mail or report file ('-' for standard input)")
    ap.add_argument("-o", "--output", help="write the JSON here instead of printing it")
    ap.add_argument("--fixture", help="save as a test fixture (sorted keys, the user's text removed)")
    args = ap.parse_args()
    if args.file == "-":
        text = sys.stdin.read()
    else:
        with open(args.file, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    report = decode(text)
    if args.fixture:
        report.get("report", {})["text"] = ""
        with open(args.fixture, "w", encoding="utf-8") as fh:
            json.dump(report, fh, ensure_ascii=False, indent=1, sort_keys=True)
        print(f"Saved {args.fixture}")
        return
    out = json.dumps(report, ensure_ascii=False, indent=1)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(out + "\n")
        print(f"Saved {args.output}: {report.get('product')} {report.get('integration', {}).get('version')}, "
              f"{report.get('report', {}).get('area')}")
    else:
        print(out)


if __name__ == "__main__":
    main()
