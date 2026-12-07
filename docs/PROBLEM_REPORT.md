# Report a problem

When something is wrong, you can send a report to Cozify's support with the data needed to find the fault already in it.

1. Open *Settings → Devices & services → Cozify Hub (dev) → Configure → Report a problem*. The dashboard's *Diagnostics* view has a button that takes you to the integration page.
2. Choose what it is about and when it happened, and write what happened in your own words.
3. On the next page, press *Open the mail*. Your mail app opens a finished mail to support@cozify.fi. Read it, add anything you like, and send it.

Nothing is sent by Home Assistant. Your own mail app sends the mail, and you see everything in it first.

If your mail app does not open, or there is more data than fits in a mail link, download the report file from the same page and attach it to a mail to support@cozify.fi. The download link works for 30 minutes.

Closing the page changes none of your settings and does not reload the integration.

## What the report contains

- Versions of the integration, Home Assistant and the hub firmware, language, time zone and currency.
- How the hub is connected (local or cloud), whether the integration is read-only, how many devices, rules, scenes and rooms there are, and how many days are left of the hub key and the cloud login (days only, never the keys).
- Your settings in the integration (which features are on; the hub address only as "set").
- How long ago the hub was last read successfully, and the last error if it failed.
- Your devices (name, type, manufacturer, model, abilities, whether they answer, when the hub last heard from them and what they report), your rules (name, type, on or off) and your scenes (name).
- The integration's own warnings and errors since Home Assistant started, and the kinds of open repair items.

## What it never contains

The hub id, device ids, serial numbers, MAC and IP addresses, host names, Wi-Fi names, passwords, keys and tokens, mail addresses, entity ids, and the names of rooms.

The names of your devices, rules and scenes are included, because a fault such as "the curtain is shown as a lamp" cannot be found without them. Turn off *Include the names of my devices, rules and scenes* to send them as "device 1", "rule 1" and "scene 1".

If the full report is too long for a mail link, the mail carries less: first the devices without what they report, then only the devices that do not answer, then no devices. The downloaded file always has everything.

## For support and developers

The data is a block at the end of the mail, between `-----BEGIN COZIFY HOMEASSISTANT REPORT-----` and `-----END COZIFY HOMEASSISTANT REPORT-----`. The subject is `Cozify HUB HomeAssistant: <area> (<version>)`. To read it:

```
python tools/decode_report.py saved-mail.eml
python tools/decode_report.py saved-mail.eml --fixture tests/fixtures/report_x.json
```

`data` holds: `loaded`, `hub_firmware`, `connection`, `access`, `counts`, `hub_key_days_left`, `cloud_token_days_left`, `invert_covers`, `options`, `last_poll_seconds_ago`, `last_poll_error`, `issues`, `log`, `devices_included` (`all`, `without_state`, `unreachable_only` or `none`), `device_types` (only when the list is cut to the unreachable devices), `devices`, `rules` and `scenes`.

The beta test report (see [BETA_TESTING.md](BETA_TESTING.md)) is the same kind of mail with `kind: "beta"`. The format is shared with the Cozify HAN integration: see [PROBLEM_REPORT_STANDARD.md](PROBLEM_REPORT_STANDARD.md).

Reporting a problem is a permanent part of the integration, also in production. It has one switch, `PROBLEM_REPORT` in `custom_components/cozify_hub_dev/report.py`, which is `True`. It is independent of the beta test programme (`BETA_PROGRAM` in `beta.py`).
