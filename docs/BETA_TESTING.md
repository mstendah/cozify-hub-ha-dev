# Beta testing: curtains, valves, ventilation, air conditioners and setpoints

Version 0.5.0 added support for several device families that were built from the Cozify API documentation and
have never been checked against real devices. If you own one, you can help by checking that it behaves as
described below and sending us a short report. You do not need to know anything technical.

## The easy way: the test report inside Home Assistant

From version 0.5.8 the integration notices when your hub has one of these devices and asks you for a report:

1. Open **Settings > System > Repairs**. There is an item **Help test your Cozify devices** (it also shows as a
   notification in Settings). If you do not want to take part, choose **Ignore**.
2. Open it and read the first page. It says exactly what the report contains. Nothing is sent automatically.
3. Try the devices (see "What to check" below), then answer the questions: Yes, No or Not tested. Add notes if you
   like.
4. On the last page, press **Open the email to support@cozify.fi**. Your own mail app opens with the message
   filled in. Press send, and leave the long block of text at the end of the message as it is.
   If no mail app opens, press **Download the report file** and attach the file to an email to support@cozify.fi.
5. Press Submit. The reminder goes away until the next version of the integration.

Want to send it again later? Open the hub device (Settings > Devices & services > Cozify Hub (dev)) and press the
button **Beta test report**; the item comes back in Repairs.

The report contains: the versions of the integration, Home Assistant and the hub; the option "Reverse curtain and
blind positions"; which device families you have and how many devices of each; your answers and notes; and for each
beta device its type, manufacturer, model, abilities and the state it reports to the hub. Devices, rooms, scenes,
rules and the hub are only numbered ("Device 3"), and names found in the notes or in the device states are replaced.
It contains no tokens or keys, no email address and no network address. Notes are your own words, so do not write
anything private there.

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

## The other way: the diagnostics file

Use this if the report above does not work for you, or if we ask for it.

1. In Home Assistant open **Settings > Devices & services > Cozify Hub (dev)**.
2. Click the three dots next to the hub entry and choose **Download diagnostics**.
3. Send the file to us together with a short note: which device, what you tried, what happened, and what you
   expected.

The file contains no names (devices, rooms, scenes, rules and the hub are numbered, for example "Device 3"), no
tokens or keys, no e-mail address and no network address. It does contain what each beta device reports to the
hub (its state), the manufacturer and the model, and the integration and hub versions. Open it in a text editor
before sending if you want to see for yourself.

## For Cozify support

Each report arrives as an email to support@cozify.fi with the subject `Cozify HUB HomeAssistant: beta test (<version>)`,
a readable summary (versions, answers, notes) and, at the end, a block between
`-----BEGIN COZIFY HOMEASSISTANT REPORT-----` and `-----END COZIFY HOMEASSISTANT REPORT-----`: the full report as
compressed text, in the format shared with the problem reports ([PROBLEM_REPORT_STANDARD.md](PROBLEM_REPORT_STANDARD.md),
`kind` is `beta`). The block may be quoted (`>`) or have Windows line endings; that does not matter. If the report was too
long for the email link, the mail says so and the tester is asked to attach the downloaded report file instead (it
starts with `Subject:` and `To:` lines and holds the same block).

Save the email or the file as text and decode it with the tool in this repository (Python 3, standard library only, Home
Assistant is not needed). The same tool decodes problem reports:

    python tools/decode_report.py mail.eml                    # prints the report as JSON
    python tools/decode_report.py mail.eml --fixture beta.json  # saves it as a test fixture, the tester's text removed

In the report, `data.answers` holds the tester's answers per family (`yes`, `no` or `not_tested`); a `no` or a note
(`report.text`) on a family is the thing to look into. `data.beta_devices` holds one entry per beta device (anonymous id,
manufacturer, model, capabilities, raw state and, for air conditioners, `mode_capabilities`).

To turn the beta programme off in a production build, set `BETA_PROGRAM = False` in
`custom_components/cozify_hub_dev/beta.py`: no repair item and no button are created. Reporting a problem
([PROBLEM_REPORT.md](PROBLEM_REPORT.md)) is a separate switch and stays on.
