# Report a problem

When something is wrong, you can send a report to Cozify's support with the data needed to find the fault already in it. The mail is plain text: you can read every word of it before you send it.

1. Open *Settings → Devices & services → Cozify Hub (dev) → Configure → Report a problem*. The dashboard's *Diagnostics* view has a button that takes you to the integration page.
2. Choose what it is about and when it happened, and write what happened in your own words.
3. On the next page, press *Open the mail*. Your mail app opens a finished mail to support@cozify.fi. Read it, add anything you like, and send it.

Nothing is sent by Home Assistant. Your own mail app sends the mail, and you see everything in it first.

A mail link can only be so long (6000 characters). The mail therefore holds the most important data, and its last line says what was left out, for example `Not included in this mail: 14 more devices, 31 log lines (they are in the report file).` The report file on the same page holds all of the data: download it and attach it to the mail when the fault is about something the mail left out, or if your mail app does not open. The download link works for 30 minutes.

If you only want to say that you tried a new kind of device (a curtain, a valve, ventilation or a heat pump), choose *A new device type*: see [BETA_TESTING.md](BETA_TESTING.md).

Reports are handled on a best-effort basis; see the Disclaimer in the [README](../README.md).

Closing the page changes none of your settings and does not reload the integration.

## What the report contains

- Versions of the integration, Home Assistant and the hub firmware, language, time zone and currency.
- How the hub is connected (local or cloud), whether the integration is read-only, how many devices, rules, scenes and rooms there are, and how many days are left of the hub key and the cloud login (days only, never the keys).
- Your settings in the integration (which features are on; the hub address only as "set").
- How long ago the hub was last read successfully, and the last error if it failed.
- The integration's own warnings and errors since Home Assistant started, newest first, and the kinds of open repair items.
- Your devices (name, type, manufacturer, model, abilities, whether they answer, when the hub last heard from them and what they report), your rules (name, type, on or off) and your scenes (name). The devices that do not answer come first. For *A new device type* and *Something is wrong with a device* the curtains, valves, ventilation, air conditioners and setpoints come first, with everything they report, including the modes of an air conditioner.

## What it contains so that support can find your hub

The hub ID. It is in the first line of the mail and in the data, and it is the only identifier that is sent on purpose.

## What it never contains

Device ids, MAC and IP addresses, host names, Wi-Fi names, passwords, keys and tokens, mail addresses, entity ids, and the names of rooms.

The names of your devices, rules and scenes are included, because a fault such as "the curtain is shown as a lamp" cannot be found without them. Turn off *Include the names of my devices, rules and scenes* to send them as "device 1", "rule 1" and "scene 1".

## For support and developers

The subject is `Cozify HUB HomeAssistant: <area> (<version>)`. The body is English whatever the user's language: version line, `Problem:`, `When:`, `What happened:` with the user's own words, `Data the integration collected:` with one `Label: value` line per fact (lists have one indented line per device, rule or scene), and last the `Not included in this mail` line when something was left out.

The downloaded file is the same text with all data lines, followed by `Complete data:` and the complete report as indented JSON. To read the JSON:

```
python tools/decode_report.py report.txt
python tools/decode_report.py report.txt --fixture tests/fixtures/report_x.json
```

`data` holds: `loaded`, `hub_firmware`, `connection`, `access`, `counts`, `hub_key_days_left`, `cloud_token_days_left`, `invert_covers`, `options`, `last_poll_seconds_ago`, `last_poll_error`, `issues`, `log`, `devices` (for the areas `devices` and `new_device` the devices of the new families also have `mode_capabilities`), `rules` and `scenes`.

The format is shared with the Cozify HAN integration: see [PROBLEM_REPORT_STANDARD.md](PROBLEM_REPORT_STANDARD.md) (version 3). Reporting a problem is a permanent part of the integration, also in production. It has one switch, `PROBLEM_REPORT` in `custom_components/cozify_hub_dev/report.py`, which is `True`.
