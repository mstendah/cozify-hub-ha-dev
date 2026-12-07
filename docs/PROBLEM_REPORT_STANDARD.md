# Problem reports from the Cozify Home Assistant integrations: the shared standard (version 3)

**Version 3 replaces the packed block of versions 1 and 2**, because users must be able to read everything they send. There is no base64, no compression and no BEGIN/END lines any more: the mail and the file are plain text, and the file ends with the complete report as readable JSON.

Cozify HAN and Cozify HUB let a user report a problem the same way, so that support finds the reports the same way in Freshdesk and one tool reads both.

* Cozify HUB (dev) follows version 3 from 0.6.1 (`custom_components/cozify_hub_dev/report.py`, `tools/decode_report.py`). Cozify HUB keeps the feature on in production: `PROBLEM_REPORT` is `True` there too.
* Cozify HAN (dev) 1.22.3 still follows version 2 (the packed block) until it is updated. `tools/decode_report.py` reads both versions.

## Principle

Home Assistant cannot send mail. The integration prepares a finished mail that the user's own mail app sends. Nothing is sent by the integration, and the user sees everything that is sent, and can read all of it.

## Where the user finds it

*Settings → Devices & services → the integration → Configure → Report a problem.* It is always there, also when nothing is known to be wrong. The dashboard's diagnostics view has one button that opens the integration page.

Two pages:

1. **What is wrong**: what it is about (a list), when it happened (a list), what happened (free text), and a switch for sending the user's own names.
2. **Send**: a `mailto:` link with recipient, subject and text filled in, and a link to the report as a file (a signed link to an authenticated view, valid 30 minutes). The address and subject are also shown as text. The page says that the mail holds the most important data in readable text, that the file holds all of it, and to attach the file when the fault is about something the mail left out. Closing the page changes no options and reloads nothing.

## The mail

| Part | Value |
|---|---|
| To | `support@cozify.fi` |
| Subject | `<Product> HomeAssistant: <area in English> (<version>)` |

- `<Product>` is `Cozify HAN` or `Cozify HUB`. The subject starts with it.
- The word `HomeAssistant` (one word, this spelling) is in every subject. Support searches for it.
- Example: `Cozify HUB HomeAssistant: devices (0.6.1)`.

Body, in this order. The labels are in English whatever the user's language, so support reads every report the same way:

```
<integration name> <version> · Home Assistant <version> · <language>
Problem: <area in English>
When: <when in English>

What happened:
<the user's own words, unchanged; "-" when empty>

Data the integration collected:
<Label>: <value>, <value>
<Label>: <value>
  <indented line per list item: one device, rule or scene per line>
...
Not included in this mail: 14 more devices, 31 log lines (they are in the report file).
```

The user's own text is never translated, shortened or scrubbed: it is theirs.

The data lines are built from the same JSON as the file, so the names are hidden when the names switch is off. Each product chooses its lines. HUB uses this priority order: hub firmware, connection, access, last poll and last poll error, days left of the hub key and the cloud token, counts, options that matter, open issues, the newest warnings and errors from the log (newest first, one line each, shortened to about 200 characters), the devices that do not answer (name, type, model, last seen), the other devices that matter for the chosen area with a compact one-line state (`key=value` pairs), then rules and scenes. For the areas `devices` and `new_device` the devices of the new families (curtains, valves, ventilation, air conditioners, setpoints) come first among the device lines, with their whole raw state and `mode_capabilities`.

### Length

The whole `mailto:` link, measured after percent-encoding, is at most **6000 characters** (longer links are cut by some mail apps). Add lines in priority order and stop before the first line that would not fit; then end with one line that says what was left out, by kind and count, as in the example above. The user's own words are never shortened or dropped. If the words alone leave no room, the mail has the header, the words and the "Not included" line, and the send page offers the report file to attach instead.

## The file

```
Subject: <the subject>
To: support@cozify.fi

<the same text as the mail, but with ALL data lines, no length limit, no "Not included" line>

Complete data:
  <the complete report JSON, json.dumps(report, indent=2, ensure_ascii=False), every line indented two spaces>
```

The file name is `cozify-<product>-report-<date>-<time>.txt`.

## The JSON

```json
{
  "schema": 3,
  "product": "han",
  "kind": "problem",
  "integration": {"domain": "...", "name": "...", "version": "..."},
  "ha": {"version": "...", "language": "...", "time_zone": "...", "currency": "..."},
  "report": {"area": "...", "when": "hour|today|day|week", "made": "<UTC ISO time>", "names": true, "text": "..."},
  "data": { }
}
```

- `schema` is 3. `product`: `han` or `hub`. `kind` is always `problem`.
- `report.area`: shared ids `values`, `connection`, `dashboard`, `other`; each product adds its own (`appliances` and `price` for HAN; `devices`, `new_device`, `rules`, `scenes` for HUB).
- `data` is the product's own. Keep it flat and named by what things are, never by entity id.
- `data.log`: the integration's own warnings and errors since start (at most 40 lines), and `data.issues`: the kinds of open repair issues. Both products have these.

## The device identifier

The serial number or hub ID of the product is sent on purpose, so that support can find the device: in the first line of the mail and in the data section. Hub: the hub ID.

## Never in the mail or the file

Other serial numbers, MAC and IP addresses, Wi-Fi names, host names, tokens and keys, mail addresses, entity ids, config entry ids, and the names of rooms and of devices that are not the subject of the report. Options that hold such things are reported as "set" or as a count.

The user's own names for the things the report is about are included by default, because a fault such as "the curtain is shown as a lamp" cannot be found without them. The switch on the first page replaces them with `device 1`, `rule 1`, `scene 1` (a fitting word per product), in the mail and in the JSON.

A test must prove it: build a report from a setup with known private values and search the whole mail and the whole file for each of them.

## One switch

A constant (`PROBLEM_REPORT`) turns the whole feature off: the menu item, the dashboard button, the view. A build that must not offer the feature sets it to false; the production build of HAN does so until Cozify decides.

## Texts

Swedish, Finnish and English. No apostrophes in the texts of the pages (they break Home Assistant's text formatting).

## Reading a report

`python tools/decode_report.py report.txt` prints the JSON. It finds the JSON after `Complete data:` in the file, also when the file was forwarded as quoted text (`> ` in front of every line) or has CRLF line ends, and it still reads the packed block of version 1 and 2 reports. `--fixture path.json` saves it as a test fixture with the user's text removed. The tool needs only Python. For everyday support the mail itself is enough to read; the file adds everything the mail left out.
