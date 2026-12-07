# Helping to test a new device type

Curtains, valves, ventilation, air conditioners and setpoints were built from the Cozify API documentation and have
not been checked against many real devices. If you own one, you can help, and you do not need to know anything
technical.

1. Try the device in Home Assistant: open and close the curtain, set the valve, change the mode of the heat pump.
2. Open **Settings > Devices & services > Cozify Hub (dev) > Configure > Report a problem**.
3. Choose **A new device type (curtain, valve, ventilation, heat pump)**. Write what you tried and what happened,
   **also when everything works**. "The curtain opens and closes, 100 % is open" is a useful report.
4. Open the mail on the next page and send it. Nothing is sent by Home Assistant: your own mail app sends it, and you
   see everything in it first. If the mail says that something was not included, attach the report file from the same page.

The mail is plain text that you can read. For this choice it starts the list of devices with your curtains, valves,
ventilation, air conditioners and setpoints and what each reports to the hub, including the modes an air conditioner
offers. It never contains the hub id, device ids, addresses, keys, mail addresses, entity ids or room names. See
[PROBLEM_REPORT.md](PROBLEM_REPORT.md) for the whole list. Turn off *Include the names of my devices, rules and
scenes* if you want the names numbered instead.

## What to check

Write down what you saw, also when everything works.

**Curtains and blinds**
* Does 100 % mean fully open, and 0 % fully closed? If it is the other way round, turn on **Reverse curtain and blind
  positions** (Configure > Connection and settings) and tell us that you needed it.
* Does the position follow the curtain while it moves, and end at the right value? If the device can tilt, does it work?

**Valves**
* Is the scale right (100 % fully open)? Does the valve react when you set a value, and does the shown value follow?

**Ventilation and fans**
* Which operating modes and fan speeds does the unit offer, and do they match what it really does? If there is a
  fireplace function, does the switch work?

**Air conditioners and heat pumps**
* Does each mode (auto, cool, dry, heat, lowheat) do what it says? Do the fan settings and swing work? Which lowest and
  highest target temperature does the device accept, and does it match the remote?

**Setpoints, values and volumes**
* Does setting the value change it on the device, within which range and in which steps? Do mute and signal switches work?

## Another way: the diagnostics file

If we ask for it: **Settings > Devices & services > Cozify Hub (dev)**, the three dots next to the hub, **Download
diagnostics**. The file has no names (everything is numbered), no tokens or keys, no mail address and no network
address, and it has the raw state of these devices in the section `beta_devices`.

## For Cozify support

A report with the area `new device type` arrives with the subject `Cozify HUB HomeAssistant: new device type (<version>)`.
Read the mail as it is. For the complete data ask for the report file, or read it with
`python tools/decode_report.py report.txt`: in `data.devices` the devices of these families carry the whole raw state
(`state`) and, for air conditioners, `mode_capabilities`. See [PROBLEM_REPORT_STANDARD.md](PROBLEM_REPORT_STANDARD.md).
