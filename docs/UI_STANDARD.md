# Cozify dashboard UI standard (shared with Cozify HAN)

Both Cozify integrations (HAN and HUB) look and behave the same where they show the same kind of thing.
This file describes the parts that are shared. When one of them changes, the other follows.

## Settings view

* Always the last tab, shown also without the advanced tabs. Title "Settings" (sv: Inställningar, fi: Asetukset).
* Two sections: **Features** (switches that change how the integration behaves, one card each) and **More** (links).
* **Settings card**: a full-width glass card (`custom:button-card`), rounded 18 px, a glowing icon in the colour of the
  function, a bold title, and a small description under it that may wrap. A switch shows its state in the title
  ("Read-only: Off") and toggles on tap; a link navigates on tap.
* Colours by function: switch of a feature blue or violet, Change settings amber (255,202,40), Report a problem
  green (129,199,132), Notices and repairs red (239,154,154).
* Always present in "More": Change settings, Report a problem (when the integration offers it), Notices and repairs.
* A grey note under the cards says what a switch costs (for example that the integration reloads for a moment).
* Without button-card the same view is made of the built-in button cards.

## Tabs and language

* Tab labels are text. With six tabs or more every tab gets an icon instead (the name stays as its label), so that
  the tab bar fits a phone. The rule is by count, so all tabs of a dashboard look alike.
* Everything shown follows the language of Home Assistant (English when it is not offered). There is no language
  setting of our own, and a stored dashboard language is ignored. Names the user typed stay as typed.

## Where things live

* Switches and links live on the Settings view only. The Technology view shows facts, not controls.
* The Diagnostics view keeps its own *Report a problem* button, because that is where the problem is seen.

## Keeping the two in step

This is a working rule, not shared code. When a generic change is made to the look of one integration, the same
change is proposed for the other, so both keep one Cozify style.

## Entity names
Every Cozify integration follows docs/ENTITY_NAMES_STANDARD.md: English names by default, option "Entity names" (English or language of Home Assistant), ids always English.
