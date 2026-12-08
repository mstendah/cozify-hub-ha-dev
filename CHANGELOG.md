# Changelog

## 0.6.7 - dev channel
Entity names are English and never change with the language.
* **Names stay English.** Every entity keeps its English name whatever language Home Assistant uses, so changing
  the language no longer renames anything. Entity ids were already English and are unchanged.
* **New choice under Configure > Settings: Entity names.** Pick English (the default) or the language of Home
  Assistant. Your own names are never touched. Changing it reloads the integration once.
* Rule for every Cozify integration: docs/ENTITY_NAMES_STANDARD.md.

## 0.6.6 - dev channel
Tab names as text, and no language setting of its own.
* **The tabs show their names** (Home, Sensors, Rules, Technology, Diagnostics, Settings), like the Cozify HAN
  dashboard. When there are six tabs or more, which is when the advanced tabs are on, every tab shows an icon instead,
  so that they fit a phone.
* **The dashboard always follows the language of Home Assistant.** The Language field is gone from the dashboard
  editor, and a language that is still stored in an older dashboard is ignored.

## 0.6.5 - dev channel
English-first dashboard addresses.
* **The dashboard tabs have English web addresses.** For example `/home`, `/sensors`, `/rules`, `/technology`,
  `/diagnostics` and `/settings` instead of the Swedish names used before. The texts on the tabs still follow the
  language of Home Assistant. If you have bookmarked a tab address or linked to one from another dashboard, update
  the link.

## 0.6.4 - dev channel
A Settings tab in the look of Cozify HAN.
* **A new Settings tab** on the dashboard, always the last one. It has the read-only switch, now as a glowing card with
  a short explanation, and links to *Change settings*, *Report a problem* and *Notices and repairs*, all in the same
  style as in Cozify HAN. The tab is there also when the advanced tabs are off.
* The read-only switch is no longer on the Technology tab, so the tab only shows facts.

## 0.6.3 - dev channel
Support can find your hub from a problem report.
* **The hub ID is in the report.** The mail from *Report a problem* now starts with the ID of your hub, and the data
  holds it too, so support can find the hub without asking. Network addresses, passwords, keys, entity ids and the
  names of rooms are still never included, and you still see everything before you send it. The text on the first
  page of the report says so.
* The options menu entry is now just *Report a problem*, so it is no longer cut off on a phone.

## 0.6.2 - dev channel
Swedish and Finnish all the way, and a note about support.
* **Everything is in English, Swedish and Finnish.** Until now only the options pages were translated. Now the
  setup and discovery pages, the options, the services (names and fields), the device triggers, the error messages
  and the names of the entities follow the language of Home Assistant. English is used when your language is
  something else. Texts that were not translated before include sensor names such as *Energy today* and *Phase 1
  power*, the hub sensors, the doorbell, the switches and numbers for volume and mute, and the states of the
  ventilation, fan and heat pump sensors.
* **Nothing is renamed or lost.** Your entity ids and unique ids stay the same, and in English the names are the
  same as before. A name is made when an entity is first added, so existing entities keep their ids if you change
  the language. The rule switches still show the name you gave the rule in the hub, now with the prefix in your
  language (*Regel:* in Swedish, *Sääntö:* in Finnish).
* **Errors are translated.** For example a scene or rule that cannot be found, a rule that cannot be installed, and
  a hub that does not answer a command now give a message in your language.
* **The dashboard** shows the states of the read-only tiles and the ventilation presets the way Home Assistant
  translates them.
* **A note about support.** Cozify HUB for Home Assistant is a contribution by Cozify to the Home Assistant
  ecosystem. It is not covered by the professional support of Cozify, it is supported on a best-effort basis, and it
  is open to the community for further development. The note is on the first page when you add the integration, on
  the page for a hub that was found on the network, and in the README, which also says how to get help. The first
  page of *Report a problem* says that reports are handled on a best-effort basis.
* The text of the report mail stays in English, so that support can always read it.

## 0.6.1 - dev channel
Problem reports you can read, and the beta test is gone.
* **Reports are plain text.** The mail from *Report a problem* no longer ends with a block of unreadable
  characters. Everything in it is readable: the versions, how the hub is connected, the newest warnings, the devices
  that do not answer, your devices with what they report, your rules and scenes. The mail holds the most important
  lines that fit in a mail link (6000 characters) and its last line says what was left out. The report file on the
  same page holds all of it, ending with the complete data as readable text; attach it when the fault is about
  something the mail left out. Your own words are never shortened. The format is version 3 of
  [docs/PROBLEM_REPORT_STANDARD.md](docs/PROBLEM_REPORT_STANDARD.md). `tools/decode_report.py` reads the new files and
  the old packed ones.
* **New report area: *A new device type*.** For curtains, valves, ventilation and heat pumps: try the device, then
  report (also when everything works). The mail lists those devices first, with everything they report, including the
  modes of an air conditioner. The same goes for *Something is wrong with a device*.
* **The beta test is removed.** The repair item *Help test your Cozify devices*, the button *Beta test report* and the
  guided questions are gone: *Report a problem* is now the only way to report, and it can do everything the beta
  report did. The old repair item and button are removed from your installation automatically; nothing else changes.
  [docs/BETA_TESTING.md](docs/BETA_TESTING.md) now explains how to help test a new device type.
* Texts in English, Swedish and Finnish.

## 0.6.0 - dev channel
Report a problem to Cozify support from inside Home Assistant.
* **Report a problem.** *Settings > Devices & services > Cozify Hub (dev) > Configure* now starts with a menu:
  *Connection and settings* (as before) and *Report a problem*. You say what it is about, when it happened and what
  happened, and get a finished mail to support@cozify.fi that your own mail app sends. Nothing is sent by Home
  Assistant, and you see everything first. The same report is also offered as a file (link valid for 30 minutes),
  which is used when there is more data than fits in a mail link.
* **What is in it, and what is not.** Versions, how the hub is connected, counts, your devices, rules and scenes with
  what they report, the integration's own warnings and errors. Never the hub id, device ids, addresses, keys, mail
  addresses, entity ids or room names. A switch leaves out your own names (they become device 1, rule 1, scene 1).
* **A button on the dashboard.** The Diagnostics view has a *Report a problem* button (Rapportera ett problem,
  Ilmoita ongelmasta) that opens the integration page.
* **One format for all Cozify integrations.** Reports follow the shared standard in
  [docs/PROBLEM_REPORT_STANDARD.md](docs/PROBLEM_REPORT_STANDARD.md), the same as Cozify HAN. The beta test report now
  uses it too (subject `Cozify HUB HomeAssistant: beta test (<version>)`), and its download is a text file.
  `tools/decode_beta_report.py` is replaced by `tools/decode_report.py`, which reads both kinds of report.
* Reporting a problem is a permanent part of the integration. The beta test programme remains a separate switch.
* Texts in English, Swedish and Finnish (the options pages of the Swedish and Finnish versions are now translated too).

## 0.5.10 - dev channel
* Fixes the texts of the beta test repair so they pass Home Assistant's validation (a fixable repair may not have
  its own description; the same information is in the first step of the guide). No change in behaviour. (0.5.9 was never published.)

## 0.5.8 - dev channel
Beta testing made easy and visible inside Home Assistant.
* **Guided beta test.** When the hub has curtains, valves, ventilation, air conditioners or writable values, a
  repair item **Help test your Cozify devices** appears in Settings > System > Repairs (Ignore it if you do not want
  to take part). It explains exactly what is reported, asks a few yes / no / not tested questions for the device
  families you have, and ends with a link that opens your own mail app with a ready-made email to
  support@cozify.fi. Nothing is ever sent automatically. A button **Beta test report** on the hub device
  (also in read-only mode) brings the item back.
* **Report file as a fallback.** The last page also offers the same report as a download
  (`cozify-hub-beta-report.json`, signed link valid for 30 minutes). If the report is too long for an email link,
  the email asks to attach that file instead.
* **Anonymous.** The report reuses the diagnostics anonymiser: no names, ids, tokens, email or addresses.
* New `tools/decode_beta_report.py` turns a saved email back into JSON and, with `--fixture DIR`, into one test
  fixture per device. Standard library only.
* Sending the report stores `beta_reported` in the options and does not reload the integration; the item returns
  only with a newer version. The whole programme is one switch (`BETA_PROGRAM` in `beta.py`).
* Texts in English, Swedish and Finnish (new `translations/sv.json` and `fi.json` with the beta texts).
* Tests: 127.

## 0.5.7 - dev channel
Dashboard fixes from a live test.
* **Devices that do not answer are hidden on the Sensors tab**, and a room with nothing left to show disappears with
  its heading. Entities that no longer exist in Home Assistant are left out of the dashboard altogether.
* **Unnamed devices** are shown as "Unnamed device" (Namnlös enhet, Nimetön laite) instead of "?".
* **Room headings no longer show the fridge or freezer temperature** as the temperature of the room.
* **Pressure is shown in hPa without decimals**, and the energy line says "today" (idag, tänään).
* **Rules with the same name can be told apart**: each rule tile lists the devices it reads from and acts on.
* **Technology tab:** the connection graph has an ordinary heading instead of a double-size title, and the read-only
  tile uses the full width.
* Tests: 114.

## 0.5.6 - dev channel
Beta programme: the diagnostics file is now safe to share and detailed enough to verify the 0.5.0 device families.
* **New `beta_devices` section in the diagnostics.** Every device with a curtain, blind, valve, ventilation, fan,
  air conditioner, setpoint, value, speaker or signal capability is listed with manufacturer, model, type, sorted
  capabilities, its full raw `state` and `mode_capabilities` (air conditioners), so a tester's file can be checked
  against our assumptions and turned into a test fixture.
* **No names in the diagnostics.** Device, room, scene, rule and hub names (which can contain personal names) are
  replaced with stable placeholders (`Device 1`, `Room 2`, ...); device ids become `dev-1`, ... in the same order
  every time. The hub name and hub id are redacted like the token, key, email and address already were, and the
  "device types without a dedicated platform" list no longer carries device names.
* New [docs/BETA_TESTING.md](docs/BETA_TESTING.md) tells testers what to check per device family and how to send
  the file.
* Tests: 109.

## 0.5.5 - dev channel
* **The dashboard updates reliably behind Cloudflare.** The dashboard script was loaded as
  `cozify-hub-dev-strategy.js?v=<version>`, and a proxy in front of Home Assistant (Cloudflare caches `.js` files for
  four hours) kept serving the old script after an update. The address now also carries a hash of the file, so every
  change gets a new address that no cache has seen. Needs one restart of Home Assistant to take effect.
* Tests: 108.

## 0.5.4 - dev channel
Dashboard: calmer, shorter and more luxurious after a review on a live installation.
* **Devices that do not answer are left out of *Home*.** They are listed under *Diagnostics*; a room where nothing
  answers disappears, and so do room badges without a value. Instead, one small red chip at the top
  ("12 not answering ›") opens *Diagnostics*.
* **Active now:** at the very top, a flame and the name of every large consumer that is on (over 100 W, a heating
  thermostat or a running known appliance), without watts. The red *Offline* tile is gone.
* **Compact tiles:** three per row on a phone (icon, name, state; brightness or current → target temperature),
  so *Home* is about half as long. Active tiles glow and colour their state.
* **Power** at the top comes from the electricity meter when the hub has one (a device that measures but controls
  nothing), so sockets are not counted twice.
* ***Technology* and *Diagnostics* are glass panels** with coloured status dots instead of tables and emoji:
  the *Needs attention* panel glows red while something needs attention and green when all is well, HubKey and cloud
  login turn amber/red as they near expiry, and the device list is a compact list of names per room.

## 0.5.3 - dev channel
* Dashboard: powers from 1000 W are shown in kW on the *Sensors* tiles (as at the top of *Home*), missing values are
  left out of a tile's second line instead of showing a dash, and "last seen" is shown once (under *Needs
  attention*) with the date and time kept on one line.

## 0.5.2 - dev channel
* **Diagnostics fits every screen.** The device table was wider than an iPhone and was cut off on the right. It is now a
  compact list per room (✅ / ❌, 🪫 for a low battery, and when an unreachable device was last heard from) that wraps
  instead of scrolling sideways. On a computer *Needs attention* and *Devices* sit side by side.

## 0.5.1 - dev channel
Polish after testing the dashboard on a live installation (iPhone first, then desktop):
* Scene and rule names no longer repeat the hub name ("Cozify Hub Home, Mikael Rule: Fridge too warm" is now
  "Fridge too warm"). Rules are glowing tiles that switch the rule on and off with a tap.
* *Sensors* shows one tile per device: the main value large (temperature, power, CO₂ …) and the rest on the line
  below, instead of one tile per value. Unavailable values are grey. Battery voltage is left out.
* Room headings use the area's own icon. Device names wrap to two lines instead of being cut off.
* *Technology* lists only what the hub has, in plain words (local / via the cloud, full control / read-only).
* *Diagnostics* fits a phone: device and room in one column, status with a battery warning, and when an unreachable
  device was last heard from.
* The connectivity binary sensor of an unreachable device has a `last_seen` attribute (only while it is
  unreachable, so the recorder is not flooded by reachable devices).
* Tests: 107.

## 0.5.0 - dev channel
* **Every device family in the API documentation is now supported.** Earlier versions only controlled lights,
  sockets/relays, thermostats and scenes; other families either got no entity or a plain on/off switch:
  * **Curtains, blinds and shutters** (`LIFT`, `TILT`, `SHUTTER`) are `cover` entities with position, tilt and
    opening/closing state (`STATE_SHUTTER`). Before, they had no entity at all. Shutters without a position get
    open/close. New option *Reverse curtain and blind positions* (shown when the hub has curtains) for motors that
    count the other way. No stop button: the API documents no stop command.
  * **Valves** (`VALVE`) are `valve` entities with position (`STATE_VALVE.openPct`, 0.0 to 1.0; values above 1 are
    treated as percent).
  * **Ventilation units and fans** (`VU`, `FAN_MODE`) are `fan` entities: presets traveling/away/home/boost (and auto),
    speed min…max as a percentage. The fireplace function (`VU_FN_FIREPLACE`) is a switch.
  * **Air conditioners and air-to-air heat pumps** (`AIRCON`) are `climate` entities: off/auto/cool/dry/heat, a
    *low heat* preset, fan modes, horizontal swing and the temperature range per mode from the device's
    `mode_capabilities`. Commands carry the whole desired state, as IR units need. Before, they were a plain switch.
  * **Writable values** are `number` entities (setpoints, read/write values, speaker and microphone volume) and
    `switch` entities (mute, microphone mute, signal outputs without `ON_OFF`).
  * In **read-only mode** each of these is mirrored as a sensor or binary sensor (position, opening, ventilation
    mode, fan mode, aircon mode, target temperature, values), so nothing can write to the hub.
* **Ready-made dashboard** (strategy `custom:cozify-hub-dev`, under Community dashboards from HA 2026.5), modelled on
  the Cozify HAN dashboard: *Home* and *Sensors* per Home Assistant area, plus *Rules*, *Technology* and
  *Diagnostics* with *Advanced*. Luxury glowing tiles with button-card, built-in tiles without it; Swedish, Finnish
  and English. New websocket command `cozify_hub_dev/dashboard`.
* **Doorbells report `ring`** instead of `pressed` (Home Assistant requires it for doorbell event entities from
  2027.4). Other alert devices still report `pressed`. Automations that match `event_type: pressed` on a doorbell
  must be changed to `ring`; triggers on the entity state are not affected.
* Tests: 106 (new `test_controls.py`, `test_dashboard.py`).

## 0.4.3 - dev channel
* **Same icon as the production Cozify HUB integration.** The integration icon (shown in Home Assistant and in the
  Marketplace) is now the Cozify hub picture used by Cozify HUB (`PilcQ/cozify_hub`), scaled to 256 and 512 px,
  instead of the generic blue rings.

## 0.4.2 - dev channel
* **HubKeys are renewed before they expire.** Diagnostics on a live installation showed that a HubKey expires like
  the cloud token (about four weeks) and is tied to the cloud session it was fetched with: a hub whose token had been
  renewed still carried a HubKey that expired two weeks earlier. The integration now fetches a fresh HubKey from the
  cloud when the current one is within 14 days of expiring (at most once every five minutes), so the hub never has
  to reject it first. This is also what made a hub unavailable for seven minutes on 2026-12-04.
* Tests: 92.

## 0.4.1 - dev channel
* **No more duplicate areas.** A hub room is now matched against the existing Home Assistant areas by name *and
  by alias* before a new device is placed. A hub room called "Sauna" goes to an existing area "Bastun" that has the
  alias "Sauna", instead of Home Assistant creating a second area "Sauna". Rooms with no matching area keep their
  name as before, and devices already placed are not moved. When several areas match (two homes that both
  have a "Living Room"), the area that already holds devices of the same hub wins, so homes are not mixed.
* Tests: 91 (new `test_areas.py`).

## 0.4.0 - dev channel
* **Hubs are found on the network.** Home Assistant's DHCP discovery now recognises Cozify hubs by their hostname
  (`Cozify <hub name>`) and Cozify MAC prefix. A new hub appears under *Discovered*; after sign-in the flow goes
  straight to that hub and uses the address it was seen at. A hub that was already added but got a new IP address
  (for example after a router restart) is followed automatically, so it stays on the fast local connection instead
  of falling back to the cloud relay. A manually set address in the options is replaced too.
* The hub id is a version-1 UUID whose node part is the hub's MAC address; this is how a hub seen on the network is
  matched to its id. The hub device now shows its MAC address (device connection), which also lets Home Assistant
  match later DHCP sightings to it.
* mDNS was checked first: the hubs do not announce themselves over zeroconf (only the Cozify HAN readers do, as
  `_http._tcp`), so DHCP is the reliable signal.
* Tests: 88 (new `test_discovery.py`).

## 0.3.1 - dev channel
* **Fewer sign-in prompts.** When the hub rejects the HubKey, the integration first fetches the current HubKey from
  the cloud and retries, and the HubKey is also fetched again every time the cloud token is renewed (the old session is
  logged out then). A single rejected poll no longer makes the entities unavailable and asks you to sign in: that
  only happens after three rejected polls in a row. Found live: one "Authentication failed" made a hub unavailable
  for seven minutes.
* **Diagnostics show credential expiry:** when the cloud token and the HubKey expire (never the values themselves).
* **Known appliances (renamed from "Appliance signals").** The option is now called *Known appliances (ground truth
  for Cozify HAN)* to make clear that nothing is learned here: you tell which device drives which appliance. The list
  no longer offers whole-house/multi-phase meters (such as Cozify HAN), lights or unnamed devices, and says how each
  device reports ("measures power", "on/off", "heating demand").
* **Hub rule and scene triggers with the same name** are now told apart by a short id suffix, e.g.
  *Hub rule "Notify according to temperature (75f5)" enabled*.
* Tests: 82 (new `test_auth.py`).

## 0.3.0 - dev channel
* **Appliance signals for Cozify HAN.** New option *Appliance signals for Cozify HAN*: pick hub devices that each
  drive one appliance. Each gets an **Appliance running** binary sensor (device class `running`), and every start
  and stop is announced as the bus event `cozify_hub_dev_appliance` (versioned payload, `schema: 1`) with power,
  duration and energy where the device measures them. Measuring plugs use power with hysteresis (on at 15 W,
  off below 5 W), thermostats their heating demand, other devices their on/off state. Works in read-only mode;
  nothing is written to the hub. Deselecting a device removes its sensor. Contract: `docs/HAN_INTERFACE.md`.
* **Hub scenes and rules as automation triggers.** The hub device now offers device triggers "Hub scene X switched
  on/off" and "Hub rule X enabled/disabled" in the automation editor. They match by id, so renaming a scene or rule
  in the hub does not break them, and they work in read-only mode.
* **New `cozify_hub_dev_event` types** `scene_activated`, `scene_deactivated`, `rule_enabled` and `rule_disabled`
  (data: `hub_id`, `type`, `object_id`, `name`, plus `scene_id` or `rule_id`/`rule_type`). Changes made from Home
  Assistant are announced as well, once the hub confirms them. The doorbell `alert` event is unchanged.
* **Ready for Home Assistant 2026.12** (found in the live log): the hub device is no longer created by unpacking a
  device info, child devices are linked with `via_device_id` where the core supports it, and thermostats use the
  native climate temperature API on cores that have it. Older cores (from 2026.2) keep working unchanged.
* Brand icons for the Marketplace/HACS validation.
* The weekly API docs sync no longer commits its report files; the pull request only contains `api_spec.json`.
  The spec's `source` now points at the published documentation.
* Tests: 75 (new `test_appliance.py` and `test_device_trigger.py`).

## 0.2.1 - dev channel
* **New sensor for analog-value devices** (`ANALOG_VALUE`), e.g. the Ouman valve position "L1 ohjaus (%)",
  "LV ohjaus (%)" and "L1 raportoitu (%)". It is enabled by default and gets the unit % when the device name
  contains "(%)" (the hub itself gives no unit). Previously these values only existed as a disabled generic
  diagnostic sensor. The old disabled `x_value` entity, if it exists in your registry, can be deleted.

## 0.2.0 - dev channel
* **Read-only mode.** A hub can now be set up (or switched in the integration options) as read-only so nothing
  can ever be written to it. It is enforced in the API client itself: every request that is not a `GET` is
  refused with `ReadOnlyError` (the one exception is the read-only `POST /rules/proposals` query), so
  services, automations and raw `send_command` calls are blocked too.
* In read-only mode the light, switch, climate and scene platforms are not loaded at all. Their state stays
  available as sensors: a **Power** binary sensor for switches/sockets/lights, a **Rule: <name>** binary
  sensor per hub rule and a **Target temperature** sensor for thermostats. Existing entries keep full control
  until the option is turned on; new setups default to read-only (shown as an extra step).
* A **Read-only mode** switch (config entity on every hub) toggles the mode straight from a dashboard or an
  automation. It only changes the integration's own setting and never talks to the hub; the entry reloads.
* Fixed: the integration now unloads the platforms it actually loaded, so switching mode no longer leaves
  lights/climate/scenes behind.
* An **Access mode** diagnostic sensor (`read_only` / `full`) lets dashboards adapt to the setting.
* Switching mode reloads the entry. Controllable entities of the other mode become unavailable in the entity
  registry and can be deleted there. README now has an entity mapping table and an example of a dashboard
  that works in both modes (`conditional` rows).
* Fixed blocking file read of the API spec inside the event loop (found in the live Home Assistant log); the
  spec is now loaded in the executor at setup. The ppm unit constant works on both old and new cores.
* Tests: 60 (new `test_readonly.py` covers the request guard, the real transport, services, entity set,
  the setup flow and the access-mode sensor).

## 0.1.1 - dev channel
* **Separated from the production integration.** This repository is the development channel: the
  integration domain is now `cozify_hub_dev` and the folder is `custom_components/cozify_hub_dev`, so it
  can be installed next to a production `cozify_hub` without clashing (entities, services, events,
  config entries and unique ids are all namespaced separately).
* Service calls are now `cozify_hub_dev.*` (e.g. `cozify_hub_dev.deploy_custom_rule`) and the doorbell bus
  event is `cozify_hub_dev_event`.
* Display name is "Cozify Hub (dev)" in HACS and in Home Assistant's integration list.
* **Upgrading from 0.1.0:** that version used the domain `cozify_hub`. Remove the old integration entry and the
  `custom_components/cozify_hub` folder, install this version and add the integration again; entities get new ids.
* Registry clean-up for removed rules/scenes now uses the domain constant instead of a hard-coded string.
* Documentation links point to `mstendah/cozify-hub-ha-dev`.

## 0.1.0
* Initial release: local-first Cozify Hub integration with cloud login, spec-driven entities,
  hub scenes and rules, custom rule deployment, rule proposals and the workload advisor.
* Built from Cozify Hub API documentation revision 0.8.
