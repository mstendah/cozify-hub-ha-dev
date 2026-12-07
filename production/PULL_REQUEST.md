# Cozify Hub for Home Assistant: initial release (1.0.0)

This adds the first release of Cozify Hub for Home Assistant: a custom integration for Cozify hubs that uses the
documented Cozify Hub API, prefers the local network and falls back to the Cozify cloud relay.

## What it does

* All device families in the Hub API documentation as Home Assistant entities: lights, sockets and relays,
  thermostats, air conditioners, curtains and shutters, valves, ventilation and fans, numbers, doorbells, power and
  energy meters, sensors, hub scenes and hub rules.
* Hub scenes and rules as automation triggers; custom Python rules can be installed, upgraded and inspected;
  a workload advisor suggests what belongs on the hub.
* A ready-made dashboard (normal and advanced), phone first, grouped by Home Assistant area.
* Local discovery, automatic follow-up of address changes, cloud relay fallback, optional read-only mode.
* English, Swedish and Finnish, following the language of Home Assistant.
* *Report a problem*: a finished plain-text mail to support@cozify.fi that the user reads and sends from their own
  mail app. It includes the hub ID so support can find the hub, and never network addresses, secrets or entity ids.

## Quality

* 207 automated tests, ruff and hassfest in CI. Dashboard checked on phone and desktop size.
* Entity names and ids are guarded by a baseline test so later releases do not rename them.

## Not verified yet

* Swedish and Finnish in a live UI and a native-speaker read of those texts.
* The mail link opening a mail app on iPhone.
* The disclaimer shown when adding the integration.

## Support note

This integration is a contribution to the Home Assistant ecosystem. It is not covered by Cozify's professional
support, is supported on a best-effort basis, and is open to the community. Before the first release
support@cozify.fi should be told that mails with "HomeAssistant" in the subject will start arriving.

## To decide before merging

* Domain (`cozify_hub` assumed), name and repository location.
* Copyright holder in the licence (MIT, currently Mikael Stendahl).
* Heating demand scale reported by the hub (0..1 or 0..100) and how the doorbell alert should be shown.
