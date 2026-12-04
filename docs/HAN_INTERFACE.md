# Interface to Cozify HAN: appliance signals

Cozify HAN (dev) learns appliances from the whole-house meter data (see its
`docs/APPLIANCE_LEARNING.md`). Learning needs examples with a known answer. The Cozify Hub
often knows the answer: a measuring plug in front of the dishwasher, the relay that switches
the sauna heater, a thermostat that runs an electric radiator. This integration turns such
devices into **appliance signals** that Cozify HAN can use as ground truth.

The two integrations stay independent. They only share Home Assistant's event bus and
entities, so either one can be installed, updated or removed on its own.

## What the hub side provides

These are not learned appliances. The user tells which hub device drives which appliance:
*Settings -> Devices & services -> Cozify Hub (dev) -> Configure -> Known appliances (ground
truth for Cozify HAN)*. Pick only devices that each drive **one** appliance. Whole-house and
multi-phase meters (such as Cozify HAN itself), lights and unnamed devices are not offered.

| Hub device | Signal source | Running when |
| --- | --- | --- |
| Has `ACTIVE_POWER` (measuring plug, metering relay) | `power` | power >= 15 W; stops below 5 W (hysteresis) |
| Thermostat (`CONTROL_TEMPERATURE`, not AIRCON) with heating demand | `heating_demand` | heating demand > 0 |
| Any other on/off device (`ON_OFF`) | `switch` | the device is on |

For every selected device:

* **Entity** `binary_sensor.<device>_appliance_running` (device class `running`). Attributes:
  `appliance`, `source`, `running_since`, `last_run_duration_s`, `last_run_energy_wh`,
  `last_run_avg_power_w`, `last_run_peak_power_w`, `signal_schema`.
* **Bus event** `cozify_hub_dev_appliance` on every start and stop.

Works in read-only mode (nothing is written to the hub). The state the device is in when Home
Assistant starts is taken over silently; only later changes are announced. A run that was
already under way at start ends with an `off` event without duration or energy, because its
start is unknown. An unreachable device produces no events.

## Event contract (schema 1)

```yaml
event_type: cozify_hub_dev_appliance
data:
  schema: 1                  # bumped only on breaking changes; consumers must check it
  hub_id: "…"                # Cozify hub id
  device_id: "…"             # hub device id (stable across renames)
  entity_id: binary_sensor.kitchen_dishwasher_plug_appliance_running   # may be null
  appliance: "Dishwasher plug"   # hub device name = the label
  room: "Kitchen"            # hub room, may be null
  source: power              # power | heating_demand | switch
  state: "on"                # on | off
  timestamp: 1764850000.123  # epoch seconds; the hub's report time when recent, else poll time
  # on:  power_w = the first measured power (power source only)
  # off: duration_s, and for the power source energy_wh, power_w (average), peak_w
```

Fields that do not apply are left out rather than sent as null. New optional fields may be
added within schema 1.

## How Cozify HAN can use it

* **Today, without changes on the HAN side:** add the `… appliance running` sensors to the HAN
  option *Devices that give hints*. An event that starts when one of them switches on is
  labelled with that entity.
* **Planned (HAN thread):** listen to `cozify_hub_dev_appliance` directly. Pair the HAN cycle
  that starts within a few seconds of an `on` event with that appliance (`appliance` as the
  name, `device_id` as the stable key), and check it against `power_w`/`duration_s`/`energy_wh`
  of the `off` event. Measured plugs (`source: power`) are the strongest labels: they give the
  appliance's own power, so HAN can confirm the step size before it learns from the example.

## Limits

* A plug only knows what is plugged into it; a power strip with several devices is one label.
* Power reports from plugs can lag a few seconds; `timestamp` uses the hub's report time
  when it is recent to keep the alignment tight.
* Loads below the HAN detection threshold (about 80 W) will not match any meter step.
