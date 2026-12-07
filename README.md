# Cozify Hub (dev) for Home Assistant

A [HACS](https://hacs.xyz) custom integration for [Cozify](https://cozify.fi) hubs. It talks to the
documented Cozify Hub API, prefers your **local network** and falls back to the **Cozify cloud relay**.

## Disclaimer

Cozify HUB for Home Assistant is a contribution by Cozify to the Home Assistant ecosystem. It is not covered by
Cozify's professional support. It is supported on a best-effort basis and is open to the community for further
development.

**Getting help**

* In Home Assistant: *Settings → Devices & services → Cozify Hub (dev) → Configure → Report a problem* prepares a
  finished mail with the data needed to find the fault (see [docs/PROBLEM_REPORT.md](docs/PROBLEM_REPORT.md)).
  Reports are handled on a best-effort basis.
* On GitHub: [issues](https://github.com/mstendah/cozify-hub-ha-dev/issues) for questions, faults and ideas.
  Pull requests are welcome: the code is open under the MIT licence (see [License](#license)).

What makes it different from a plain device bridge:

* **Hub assets are first-class HA citizens.** Devices, sensors, lights, thermostats, power meters,
  doorbells, hub **scenes** and hub **rules** (as switches) are all normal entities you can use in
  automations, dashboards and voice assistants.
* **Custom rules.** Deploy, upgrade and inspect the Python custom rules that run *on the hub*
  (`cozify_hub_dev.deploy_custom_rule`, `get_rule_log`) - without losing the rule instances and their settings.
* **Workload advisor.** `cozify_hub_dev.suggest_workload_split` reads your HA automations and tells you which
  should run on the hub (works offline, no round trip), which should be split, and which belong in Home Assistant.
* **Hub rule proposals.** Ask the hub which rules it recommends for a device and create them from HA.
* **Uses your areas.** Hub rooms are matched to existing areas by name or alias (give the area "Bastun" the alias
  "Sauna" and the sauna devices go there), so no duplicate areas are created.
* **Finds hubs on the network.** A Cozify hub on the LAN shows up under *Discovered*, and a hub that gets a new IP
  address is followed automatically (no switch to the slower cloud relay).
* **Hub scenes and rules as automation triggers.** "When the Cozify app switches on the scene Away" can be picked
  in the automation editor under the hub device (also in read-only mode).
* **Known appliances for Cozify HAN.** Plugs, relays and thermostats you pick announce when their appliance starts
  and stops, as ground truth for the appliance learning in Cozify HAN ([docs/HAN_INTERFACE.md](docs/HAN_INTERFACE.md)).
* **Evolves with the API documentation.** Entities are generated from a spec that is *generated from the
  official API docs* (`tools/sync_api_docs.py`), a weekly workflow opens a PR when the docs change, and
  tests fail if the docs rename something this integration relies on.

> **Own a curtain, valve, ventilation or heat pump?** These device types were built from the API documentation and
> need checking on real devices. Try yours, then use *Report a problem* (also when everything works) and choose
> *A new device type*: see [docs/BETA_TESTING.md](docs/BETA_TESTING.md).

> **Something wrong?** *Settings → Devices & services → Cozify Hub → Configure → Report a problem* prepares a finished
> mail to support@cozify.fi with the data needed to find the fault, in plain text that you can read before you send it
> (nothing is sent automatically): see
> [docs/PROBLEM_REPORT.md](docs/PROBLEM_REPORT.md).

> **Dev channel.** This repository installs as `cozify_hub_dev` so it can run alongside a production
> `cozify_hub` integration. Services are `cozify_hub_dev.*`. See [CHANGELOG](CHANGELOG.md).

## Languages

The whole integration is in English, Swedish and Finnish and follows the language of Home Assistant (English when
your language is not one of these): setup and discovery, options, services, device triggers, entity names and states,
error messages and the dashboard. The mail text of *Report a problem* is English on purpose, so support can read every
report.

## Installation

1. HACS -> Integrations -> three dots -> **Custom repositories** -> add
   `https://github.com/mstendah/cozify-hub-ha-dev` as category *Integration*.
2. Install **Cozify Hub (dev)**, restart Home Assistant.
3. Settings -> Devices & services -> **Add integration** -> *Cozify Hub (dev)*.
4. Enter your Cozify account email. Cozify sends a **one-time code** to that address; enter it.
   (The code is single use. If it fails, request a new one.)
5. Pick the hub. The integration looks for the hub on your LAN (port 8893) and stores the address;
   otherwise it uses the cloud relay. You can set/override the address under *Configure*.

Several hubs on one account: add the integration again - the existing login is reused, no new code needed.

> Cloud relay access needs the remote-access feature on the hub (HTTP 402 otherwise). Local access does not.

## Read-only mode

During setup you choose between read-only (the default for new hubs) and full control; you can change it later
under *Configure* on the integration. In read-only mode every write to the hub is blocked inside the API client,
and no switches, lights, thermostats or scenes are created. Instead you get **Power** and **Target
temperature** sensors and a **Rule: ...** binary sensor per rule, so dashboards and automations can still read
everything. Reads, rule logs and rule proposals keep working.

| Full control | Read-only |
| --- | --- |
| `switch.<device>` (sockets, relays), `light.<device>` | `binary_sensor.<device>_power` |
| `switch.<hub>_rule_<name>` | `binary_sensor.<hub>_rule_<name>` |
| `climate.<device>` | `sensor.<device>_target_temperature` (current temperature and heating demand are sensors in both modes) |
| `scene.<hub>_<name>` | not created |

The switch `switch.<hub>_read_only_mode` (configuration category) turns read-only mode on and off from a
dashboard or automation. It only changes this integration's setting; it never writes to the hub. The
diagnostic sensor `sensor.<hub>_access_mode` reports `read_only` or `full`. Existing entries keep full
control until you turn the option on. Switching mode reloads the integration; entities of the other mode become
unavailable and can be removed from the entity registry.

### Dashboards that work in both modes

Sensors keep the same ids in both modes, so use them directly. For things that change domain (rules, sockets),
list both variants in `conditional` rows; the one that does not exist stays hidden:

```yaml
type: conditional
conditions:
  - {condition: state, entity: switch.hub_rule_device_monitor, state: [on, off]}
row: {type: simple-entity, entity: switch.hub_rule_device_monitor, name: Device monitor}
---
type: conditional
conditions:
  - {condition: state, entity: binary_sensor.hub_rule_device_monitor, state: [on, off]}
row: {type: simple-entity, entity: binary_sensor.hub_rule_device_monitor, name: Device monitor}
```

(Use `simple-entity` rather than the default entity row so a switch is shown as a value, never as a toggle.)

## Entities

| Cozify capability | Home Assistant |
| --- | --- |
| `CONTROL_LIGHT` (+ `COLOR_HS`, `COLOR_TEMP`, `BRIGHTNESS`, `TRANSITION`) | `light` |
| `ON_OFF` (sockets, relays) | `switch` (`binary_sensor` Power in read-only mode) |
| `CONTROL_TEMPERATURE` | `climate` (heat, target temperature); `sensor` target temperature in read-only mode |
| `LIFT`, `TILT`, `SHUTTER` (curtains, blinds, shutters) | `cover` (position, tilt, opening/closing); `sensor` Position in read-only mode |
| `VALVE` | `valve` (position); `sensor` Opening in read-only mode |
| `VU`, `FAN_MODE` (ventilation units, fans) | `fan` (presets traveling/away/home/boost/auto, speed min…max); `sensor` mode/fan mode in read-only mode |
| `AIRCON` (air conditioners, air-to-air heat pumps) | `climate` (off/auto/cool/dry/heat, low heat preset, fan, horizontal swing, model limits from `mode_capabilities`); `sensor` Mode and Target temperature in read-only mode |
| `SETPOINT_TEMPERATURE`, `SETPOINT`, `RW_VALUE`, `PLAY_VOLUME`, `REC_VOLUME` | `number`; `sensor` in read-only mode |
| `PLAY_MUTE`, `REC_MUTE`, `VU_FN_FIREPLACE`, `SIGNAL` (without `ON_OFF`) | `switch`; `binary_sensor` in read-only mode |
| `ANALOG_VALUE` (e.g. valve position "ohjaus (%)") | `sensor` (unit % if the device name contains "(%)") |
| `TEMPERATURE`, `HUMIDITY`, `CO2`, `PRESSURE`, `LUX`, power/energy/current/phase values, battery | `sensor` |
| `MOTION`, `CONTACT`, `MOISTURE`, `SMOKE`, `TWILIGHT`, `SIREN`, battery low, reachable | `binary_sensor` |
| `GENERATE_ALERT` (doorbells) | `event` + bus event `cozify_hub_dev_event` |
| Devices selected as appliance signals | `binary_sensor` "Appliance running" + bus event `cozify_hub_dev_appliance` |
| Hub scenes | `scene` (not created in read-only mode) |
| Hub rules | `switch` ("Rule: ..."), or `binary_sensor` in read-only mode |
| Everything else the docs define | disabled, diagnostic generic `sensor`/`binary_sensor` (enable what you need) |

All controllable families are commanded with `CMD_DEVICE` and the state type the device reports (`STATE_SHUTTER`,
`STATE_VALVE`, `STATE_VENTILATION`, `STATE_AIRCON`, …), as the API documentation describes. They have been
verified against the documentation and in tests, not yet against every device model:

* **Curtains:** `liftPct` 100 is shown as open. If yours shows open when it is closed, turn on *Reverse curtain and
  blind positions* under *Configure*. The API documents no stop command, so there is no stop button. A shutter that
  reports no position (for example a 433 MHz Somfy) gets open/close only, with the last commanded state.
* **Valves:** `openPct` is documented as 0.0 to 1.0; a valve that reports values above 1 is treated as 0 to 100.

Not yet supported (shown in diagnostics): cameras and media players; use `cozify_hub_dev.send_command` for raw access.

## Ready-made dashboard

The integration ships a dashboard strategy. From Home Assistant 2026.5 choose *Settings → Dashboards → Add
dashboard → Cozify Hub (dev)* (under Community dashboards). On older versions create a dashboard with:

```yaml
strategy:
  type: custom:cozify-hub-dev
  advanced: true     # optional
```

* **Normal:** *Home* starts with the large consumers that are on (flame and name), a red chip when devices stop
  answering, lights on and power (from the electricity meter when there is one), and the hub scenes as buttons.
  Below, one section per Home Assistant area with compact tiles for the lights, sockets, thermostats, heat pumps,
  curtains, fans and valves of that room (temperature, humidity and CO₂ in the heading). Devices that do not answer
  are left out of *Home*. *Sensors* shows one tile per device (main value large, the others below) and every
  motion/door/leak/smoke sensor, per room.
* **Advanced** adds *Rules* (switch hub rules on and off), *Technology* (address, connection, access mode, firmware,
  HubKey and cloud login expiry, read-only switch, 7-day connection history) and *Diagnostics* (what needs attention,
  with when an unreachable device was last heard from, and every device per room with a status dot).
* **Luxury** (default on) uses glowing `custom:button-card` tiles when button-card is installed from the
  Marketplace; without it the built-in tile cards are used.
* Swedish, Finnish and English; the language follows Home Assistant unless set in the strategy editor (any other
  language shows English). With several hubs, pick one under *Hub*.

In read-only mode the *Home* tiles show states without controlling anything. Entities are found through the
websocket command `cozify_hub_dev/dashboard`, so renaming entities, devices or areas does not break the dashboard.

### Doorbell example

```yaml
automation:
  - alias: Blink the hall light when someone rings
    triggers:
      - trigger: state
        entity_id: event.front_door_doorbell   # event_type "ring" (other alert devices: "pressed")
    actions:
      - action: light.turn_on
        target: {entity_id: light.hall}
        data: {hs_color: [120, 100], transition: 0}
```

### Hub scenes and rules as triggers

The hub device offers device triggers for every hub scene (*switched on* / *switched off*) and every hub rule
(*enabled* / *disabled*): open an automation, add a trigger, choose *Device* and pick the hub. They also work in
read-only mode, and they keep working when the scene or rule is renamed in the hub. Under the hood each change
is a `cozify_hub_dev_event` bus event:

```yaml
triggers:
  - trigger: event
    event_type: cozify_hub_dev_event
    event_data: {type: scene_activated, name: Away}   # also scene_deactivated, rule_enabled, rule_disabled
```

The event data has `hub_id`, `type`, `object_id` (scene or rule id), `name` and `scene_id` or `rule_id`/`rule_type`.
Changes made from Home Assistant are announced too, once the hub confirms them.

### Known appliances for Cozify HAN

This is not learning: you tell which device drives which appliance. *Configure* -> **Known appliances (ground truth
for Cozify HAN)**: pick hub devices that each drive one appliance (a measuring
plug in front of the dishwasher, the sauna heater relay, a thermostat). Each gets an **Appliance running** binary
sensor and every start/stop is announced as `cozify_hub_dev_appliance` (with power, duration and energy where the
device measures them). Cozify HAN can use these as ground truth when it learns appliances from the meter data.
Contract and details: [docs/HAN_INTERFACE.md](docs/HAN_INTERFACE.md).

## Services

| Service | Purpose |
| --- | --- |
| `cozify_hub_dev.run_scene` | Turn a hub scene on/off by name or id |
| `cozify_hub_dev.set_rule_state` | Enable/disable a hub rule |
| `cozify_hub_dev.delete_rule` | Delete a rule instance (`confirm: true`) |
| `cozify_hub_dev.deploy_custom_rule` | Install/upgrade a Python custom rule, preserving instances and their settings |
| `cozify_hub_dev.get_rule_log` | Read the rule log (response data; times are UTC) |
| `cozify_hub_dev.get_rule_proposals` | Ask the hub for rule proposals for entities/devices |
| `cozify_hub_dev.create_rule_from_proposal` | Create a rule from a proposal |
| `cozify_hub_dev.suggest_workload_split` | Hub vs HA recommendations for your automations |
| `cozify_hub_dev.send_command` | Raw `PUT /devices/command` payloads for anything not modelled yet |

### Deploying a custom rule

```yaml
action: cozify_hub_dev.deploy_custom_rule
data:
  file: /config/cozify/my_rule.py     # must be in allowlist_external_dirs; or pass `source:`
  preserve_instances: true
```

Reinstalling a template with an existing type **deletes its instances on the hub** and resets their state.
The service snapshots the instances first, installs the template, recreates them with the same inputs,
outputs, extras and timers, and restores their on/off state. Needs the hub's `CUSTOM_RULES` feature.

### Workload advisor

```yaml
action: cozify_hub_dev.suggest_workload_split
data: {notify: true}
response_variable: advice
```

Each automation that touches Cozify entities gets a **hub fit score (0-100)** and a verdict:

* `move_to_hub` - only Cozify devices, no HA-only services or templates; a hub rule runs it without HA.
* `split` - trigger/device part on the hub, notification/integration part in HA.
* `keep_in_ha` - depends on presence, zones, templates, other integrations.

Safety-related sensors (smoke, moisture, ...) and cloud-only connections raise the score. It only
*suggests* - it never edits automations or rules.

## Connection model

* Local: `GET http://<hub>:8893/cc/<api>/hub/poll` every 2 s with the HubKey.
* Finding the hub: Home Assistant's DHCP discovery sees hubs by their hostname (`Cozify <hub name>`) and Cozify MAC
  prefix; the hub id is a version-1 UUID whose last part is the hub's MAC address, so a seen hub is matched to its
  id without any network call. Known hubs that changed address are updated; new hubs get a discovery card that
  goes straight to that hub after sign-in. (The hubs do not announce themselves over mDNS/zeroconf; the Cozify HAN
  readers do, as `_http._tcp`, which is how they are told apart.)
* Cloud: relay with your cloud token + HubKey every 5 s, as the API docs recommend.
* The API version prefix is derived from the hub software version; `410 Gone` triggers a re-bootstrap.
* The cloud token is refreshed automatically before it expires, and the HubKey is fetched again after every refresh
  and whenever it is within 14 days of expiring (HubKeys expire like the token, after about four weeks).
  If the hub rejects the HubKey, a fresh one is fetched from the cloud and the poll retried; Home Assistant only asks
  you to sign in again after three rejected polls in a row. Diagnostics show when the token and HubKey expire.
* Poll deltas are merged into a local mirror (devices, rooms, groups, scenes, rules).

## Keeping up with the API documentation

```
tools/sync_api_docs.py   docs -> custom_components/cozify_hub_dev/api_spec.json
tools/coverage_report.py what the integration only handles generically
.github/workflows/api-docs-sync.yml   weekly: sync, test, open a PR
tests/test_sync_tool.py  guards: curated attributes still documented, client uses documented endpoints
```

When Cozify publishes a new documentation revision the workflow regenerates the spec and opens a PR.
New capabilities immediately show up as generic diagnostic entities; curate them in
`entity_defs.py` when you know what they mean. The *API documentation revision* diagnostic sensor
shows which revision a running install was built from.

## Development

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements_test.txt
pytest
python tools/sync_api_docs.py --check
```

## Known limitations

* Colour-temperature lights use `colorMode: "ct"`; the docs only spell out `"hs"` so this is unverified.
* Rule/scene entities appear and disappear as the hub reports them; rule logs are limited by the hub's buffer.
* Zeroconf discovery is not implemented (the API docs list it as an option); LAN lookup uses the cloud
  `lan_ip` endpoint and you can set the address manually.

## License

MIT, see [LICENSE](LICENSE): free to use, change and share, which keeps the integration open to the community.
The integration is built from the public Cozify Hub API documentation.

## Releasing

Releases are automated (`.github/workflows/release.yml`, script `tools/release.sh`):

* **Run workflow** (Actions → Release): pick `patch`, `minor` or `major`. The version in `manifest.json` is bumped from the
  latest `v*` tag, a `CHANGELOG.md` section is generated from the commit subjects (unless you wrote one first),
  the change is committed, tagged `vX.Y.Z` and published as a GitHub release with that section as release notes.
* **Push**: if a push to `main` changes `manifest.json` to a version that has no tag yet, that version is released with its
  existing `CHANGELOG.md` section.

Tests must pass first. HACS then offers the new version under Update.
