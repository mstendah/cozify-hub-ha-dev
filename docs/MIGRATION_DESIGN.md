# Design: moving from Cozify HUB 0.1.x without losing anything

Status: design, not implemented. Compared against `PilcQ/cozify_hub` v0.1.2 (commit be1d528)
and this repository at 0.5.6.

## Goal

A user of the current production integration (`cozify_hub` 0.1.x) moves to this code base and keeps

* every entity id, so automations, scripts, scenes and dashboards keep working,
* recorder history and long-term statistics (they follow the entity id),
* everything set in the registries: areas, renamed entities and devices, labels, disabled and hidden flags,
* the login (no new e-mail code when the stored tokens are still valid).

Nothing is deleted, the user sees what will happen before it happens, and it can be undone.

## Version numbering

The production release is **1.0.0**, not 0.2: the major version tells users of 0.1.x that this is a new
generation (new entities, a migration, a doorbell behaviour change), and Marketplace shows it as a clear upgrade.
The dev channel (`cozify_hub_dev`) keeps its 0.x numbers until then. After 1.0.0: fixes 1.0.x, features 1.x.0,
and a new major only for a change that needs user action. The migration in situation A ships in 1.0.0 itself.

## Two situations, one core

| | A. Production upgrade | B. Trying the dev build |
|---|---|---|
| When | this code is released as `cozify_hub` 1.0.0 | a tester installs `cozify_hub_dev` next to 0.1.x |
| Domain | stays `cozify_hub` | changes to `cozify_hub_dev` |
| Trigger | automatic, at the first start after the update | offered in the config flow, user confirms |
| HA mechanism | `async_migrate_entry` (config entry version 1 -> 2) | `er.async_update_entity_platform` |

A is what customers meet, B is what beta testers meet now. Both use the same pure functions
(module `migration.py`, no Home Assistant state needed, fully unit-testable):

* `map_entry_data(old_data) -> new_data`
* `map_unique_id(platform, old_unique_id, hub_id) -> new_unique_id | None`
* `map_device_identifier(old_identifier, hub_id) -> new_identifier`

The integration domain must be a parameter everywhere, never the literal `cozify_hub_dev`.

## What differs between the two versions

### Config entry data

| 0.1.x | here | rule |
|---|---|---|
| `email`, `cloud_token`, `hub_id`, `hub_name` | same keys | copy |
| `hub_token` | `hub_key` | rename |
| `hub_host` | `host` | rename (may be empty) |
| `connection_mode` local / cloud | `prefer_local` | `local` -> true, `cloud` -> false |
| `api_environment` production / development | `cloud_base` | production -> default (the client picks the cloud by hub version), development -> `https://testapi.cozify.fi/ui/0.2` |
| (none) | `client_id` | generate as for a new entry |
| (none) | options `read_only` | false: 0.1.x could control, so must the migrated entry |

The entry's `unique_id` is the hub id in both. If the stored tokens are rejected at first setup,
the normal re-authentication flow runs; that is not a migration failure.

### Devices

0.1.x registers each device as `(cozify_hub, <device_id>)` and has no device for the hub itself.
Here it is `(<domain>, <hub_id>_<device_id>)` with `via_device` pointing at a hub device.
The existing device registry entry is **updated**, not replaced, so area, user-given name and
labels survive; the hub device is created new.

### Entities

0.1.x unique ids carry no hub id; here they are `<hub_id>_<device_id>_<key>`.

| platform | 0.1.x unique id | here (`<h>` = hub id, `<d>` = device id) |
|---|---|---|
| light | `<d>` | `<h>_<d>_light` |
| switch | `<d>` | `<h>_<d>_switch` |
| climate | `<d>` | `<h>_<d>_climate` |
| cover | `<d>` | `<h>_<d>_cover` |
| fan | `<d>` | `<h>_<d>_fan` |
| valve | `<d>` | `<h>_<d>_valve` |
| scene | `cozify_hub_scene_<scene_id>` | `<h>_scene_<scene_id>` |
| sensor | `<d>_<key>` | `<h>_<d>_<key'>`, see below |
| binary_sensor | `<d>_<key>` | `<h>_<d>_<key'>`, see below |

Sensor keys (0.1.x -> here): `temperature`, `humidity`, `pressure`, `lux`, `active_power`,
`heating_demand` unchanged; `co2_ppm` -> `co2`; `total_power` -> `total_energy`;
`power_today` -> `energy_today`; `battery_v` -> `battery_voltage`.

Binary sensor keys: `motion`, `moisture`, `twilight`, `battery_low` unchanged; `open` -> `contact`;
`alert` -> `smoke`; `siren_on` -> `siren`.

Device ids are UUIDs (36 characters), so `<d>_<key>` is split at position 36, never at the first `_`.

### Gaps that must be closed before the migration ships

These 0.1.x entities have no counterpart here today. A migrated user would lose them, so each needs
a decision (add the entity here, or list it as "not taken over") **before** implementation:

| 0.1.x entity | note |
|---|---|
| sensor `voc_ppm`, `rssi`, `battery` (%), `power`, `flow`, `flow_volume`, `flow_temperature` | check whether the generic spec-driven sensors already create them under another key; if so map, otherwise add curated sensors |
| sensor `fresh_temperature`, `supply_temperature`, `extract_temperature` | ventilation unit temperatures, same check |
| binary_sensor `low_temp`, `co_detected` | add |
| binary_sensor `alert` on a doorbell | 0.1.x shows every `alert` as "Smoke"; here a doorbell is an `event` entity. Do not map onto `smoke`; keep the old entity as a deprecated mirror for one release, with a repair that points to the event entity |
| switch on a `SIGNAL` device without `ON_OFF` | here `<h>_<d>_set_isOn`; map explicitly |
| climate on an `AIRCON` device | maps to `_climate`, but modes and features differ; automations calling `climate.set_hvac_mode` must be checked in beta |

Statistics continuity to verify per mapped sensor (same unit and meaning, otherwise HA raises a
statistics repair): `heating_demand` (0.1.x multiplies by 100, this code passes the value through:
one of them is wrong, find out which with a real thermostat), `pressure` (see the live check below: not harmless), `energy_today` (`total_increasing` there, `total` here, harmless).

### Entity ids and names

0.1.x builds names as "<device name> <suffix>" on top of `has_entity_name`, giving ids such as
`sensor.kitchen_kitchen_temperature`. The ids are **kept as they are**; that is the point of the
migration. Friendly names are recomputed by this code (cleaner), except where the user renamed an
entity, which the registry preserves. Tidying the ids is a separate, optional, later feature.

## Checked against a live 0.1.2 installation (2026-12-05)

One hub, 36 devices, 103 entities, running next to `cozify_hub_dev` 0.5.5 on the same hub.

* The unique id and device identifier shapes above are confirmed exactly.
* **70 of 103** entities map onto an entity that exists here, none of them disabled.
* **22 are bogus and must not be taken over:** 0.1.x creates a "Temperature" sensor for every light,
  showing the colour temperature in kelvin as °C (for example 2732 °C). Rule: a `temperature` sensor on a
  device that has `CONTROL_LIGHT` is "not taken over", with that explanation in the report.
* **11 `rssi` sensors** have no mapping yet. This code has signal strength for 4 of the devices under
  another key: map those and add the sensor for the rest.
* **Pressure is not harmless after all:** 0.1.x uses device class `atmospheric_pressure`, which Home Assistant
  displays in hPa; this code uses `pressure` and shows Pa. Change this code to `atmospheric_pressure`
  before migrating, or the history graph changes unit.
* Scene entity ids differ (`scene.home` there, `scene.<hub name>_home` here): kept as the old id, as designed.
* No entity or device on this installation is renamed or disabled, so the fixture still needs those cases added by hand.

### Situation B2: the dev entry already exists

On this installation both integrations are set up for the same hub, so every target unique id is already
taken by a dev entity. "Stop on conflict" would make take-over impossible exactly for beta testers. Rule for B2,
offered from the dev entry's options ("Take over from Cozify HUB"), with the plan shown first:

* for each pair, the **old** registry entry wins: the dev entity's registry entry is removed and the old one is
  moved in, so the long history and the id used in automations survive;
* the short history recorded under the dev entity id is lost, and anything that references a dev entity id
  (dashboards, automations) is listed in the plan before the user confirms;
* this is the one place the migration removes registry entries, so they are written to the undo log first.

## Procedure

### Common steps (both situations)

1. **Plan.** Read the old registry entries and build a plan: for each old entity `taken over`
   (old id -> new unique id), or `not taken over` (reason). Detect conflicts: a target unique id
   that already exists in the registry (for example a half-finished earlier attempt) is skipped and reported.
2. **Record.** Write the plan and the original values to `.storage/<domain>.migration_<hub_id>`
   before changing anything. This file is the undo log.
3. **Devices.** For each old device: `dr.async_update_device(id, new_identifiers=..., add_config_entry_id=new)`.
4. **Entities.** Rewrite each planned entity (see A / B below).
5. **Set up platforms.** Only now forward the platforms. Entities register with their new unique ids
   and adopt the existing registry entries, so ids, history and customisation carry over. Entities
   this code adds beyond 0.1.x appear as new.
6. **Report.** A repair issue (severity "warning", dismissible) summarising: N taken over, M new,
   K not taken over with names, and how to undo.

The whole procedure is idempotent: running it again maps nothing twice (already-mapped ids are
recognised by their `<hub_id>_` prefix) and finishes a run that was interrupted.

### A. Production upgrade (same domain)

`ConfigFlow.VERSION` goes 1 -> 2. `async_migrate_entry` for version 1:

* `hass.config_entries.async_update_entry(entry, data=map_entry_data(...), options={read_only: False}, version=2)`
* steps 1 to 4 with `er.async_migrate_entries(hass, entry.entry_id, callback)` returning
  `{"new_unique_id": ...}` for planned entities. Unmapped entities are left untouched; Home
  Assistant shows them as "no longer provided" and the user can delete them, nothing is removed for them.
* returns True; setup continues with step 5.

Downgrading to 0.1.x afterwards is not supported by Home Assistant (the entry is version 2); the
release notes must say "take a backup first", and the undo service below restores the registries
for anyone who reinstalls 0.1.x.

### B. From `cozify_hub` to `cozify_hub_dev` (different domain)

* The config flow (user step and discovery confirm) looks for a `cozify_hub` entry with the same hub id.
  If found, an extra step shows the plan from step 1 in plain words and asks:
  **Take over from Cozify HUB** / **Set up separately** (today's behaviour: new entities next to the old ones).
* On "take over": the new entry is created with `migrate_from: <old_entry_id>` and the mapped data
  (tokens reused, no e-mail code).
* In `async_setup_entry`, when `migrate_from` is set:
  1. disable the old entry (`async_set_disabled_by(..., ConfigEntryDisabler.USER)`), which unloads it.
     `er.async_update_entity_platform` refuses entities that are still loaded, so this must be awaited first.
  2. steps 1 to 4, entities with `er.async_update_entity_platform(entity_id, <domain>, new_config_entry_id=..., new_unique_id=..., new_device_id=...)`;
     devices also get `remove_config_entry_id=old`.
  3. remove `migrate_from` from the entry data, continue with step 5.
* The old entry stays, disabled. The repair says: "Remove the old Cozify HUB integration when you are
  satisfied. Until then you can undo."
* Running both integrations against the same hub at once (the "set up separately" choice) stays possible.

### Undo

Service `<domain>.undo_migration` (also offered from the repair issue), available while the undo log exists:
unload this entry, apply the log in reverse (unique ids, platform, config entry, device identifiers),
and in situation B re-enable the old entry and remove the new one. The log is deleted when the user
removes the old entry (B) or after 30 days (A).

## Safety rules

* Never delete a registry entry, a device or a config entry in the migration itself.
* Never start if any planned target unique id belongs to a different, live entity; report and stop.
* An exception at any step leaves the undo log in place and raises a repair with "retry" and "undo";
  setup of the entry fails rather than running half-migrated.
* No hub commands are sent during migration. Read-only data fetches only.
* Tokens are copied between entries of the same user on the same machine, never logged.

## Tests required

* Pure mapping: a table test over every platform and key above, both directions (map and undo).
  The table is generated from 0.1.x's `SENSOR_TYPES` and `BINARY_SENSOR_TYPES` so a key cannot be forgotten.
* Fixture: a registry snapshot produced by a real 0.1.2 installation (entities, devices, one renamed
  entity, one disabled entity, one area assignment, two hubs).
* A: entry v1 -> v2; entity ids, areas, names, disabled flags unchanged; unique ids rewritten; no duplicates
  after platform setup; second run is a no-op.
* B: same assertions plus platform and config entry changed, old entry disabled, undo restores the snapshot exactly.
* Interrupted run (exception after half the entities) followed by a successful retry.
* Tokens rejected at first setup -> re-authentication flow, registries already migrated and intact.

## Work split (model and effort)

| Task | Model | Effort |
|---|---|---|
| Close the entity gaps (add missing sensors, decide doorbell mirror) | Sonnet 5.5 | medium |
| `migration.py` pure mapping + table tests | Sonnet 5.5 | medium |
| Registry procedure A and B, undo, failure handling, tests | Opus 5.5 | xhigh |
| Config flow step, repair texts, translations sv/fi/en | Sonnet 5.5 | medium |
| Review of the finished change against this design | Fable 5.2 | high |

## Open questions

1. Is `heating_demand` reported by the hub as 0..1 or 0..100? Decides which side is wrong today.
2. Will production keep the domain `cozify_hub` (situation A), as assumed here?
3. For how many releases should the doorbell "Smoke" mirror live?
4. Does anyone run 0.1.x with `api_environment: development` outside Cozify? If not, that mapping can be dropped.
5. A real 0.1.2 registry snapshot is needed for the fixture: from a tester's installation.
