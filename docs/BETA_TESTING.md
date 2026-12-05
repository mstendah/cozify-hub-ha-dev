# Beta testing: curtains, valves, ventilation, air conditioners and setpoints

Version 0.5.0 added support for several device families that were built from the Cozify API documentation and
have never been checked against real devices. If you own one, you can help by checking that it behaves as
described below and sending us a diagnostics file. You do not need to know anything technical.

## What to check

Try each action in Home Assistant and see whether the device really does it. Write down what you saw, also when
everything works.

**Curtains and blinds**
* Does 100 % mean fully open, and 0 % fully closed? If it is the other way round, turn on the option
  **Reverse curtain and blind positions** (Settings > Devices & services > Cozify Hub (dev) > Configure) and tell
  us that you needed it.
* Does the position in Home Assistant follow the curtain while it moves, and end at the right value?
* If the device can tilt (slats): does the tilt slider work, and which end is open?
* Do open, close and stop work?

**Valves**
* Is the scale right: does 100 % mean fully open and 0 % closed?
* Does the valve react when you set a value, and does the shown value follow?

**Ventilation and fans**
* Which operating modes does the unit offer (for example stopped, away, home, boost), and do they match what the
  unit really does?
* Which fan speeds work, and does "auto" exist? Do the speeds match what you hear and see?
* If there is a fireplace function, does the switch work?

**Air conditioners and heat pumps**
* Which modes exist (auto, cool, dry, heat, lowheat) and does each one do what it says?
* Do the fan settings and swing work?
* Which lowest and highest target temperature does the device accept? Does the target temperature in Home
  Assistant match the remote or the unit?

**Setpoints, values and volumes** (room setpoints, read/write values, speaker or siren volume and mute)
* Does setting the value change it on the device, within which range, and in which steps?
* Do mute and signal switches work?

## How to send the diagnostics file

1. In Home Assistant open **Settings > Devices & services > Cozify Hub (dev)**.
2. Click the three dots next to the hub entry and choose **Download diagnostics**.
3. Send the file to us together with a short note: which device, what you tried, what happened, and what you
   expected.

The file contains no names (devices, rooms, scenes, rules and the hub are numbered, for example "Device 3"), no
tokens or keys, no e-mail address and no network address. It does contain what each beta device reports to the
hub (its state), the manufacturer and the model, and the integration and hub versions. Open it in a text editor
before sending if you want to see for yourself.
