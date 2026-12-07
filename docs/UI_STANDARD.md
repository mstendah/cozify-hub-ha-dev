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

## Where things live

* Switches and links live on the Settings view only. The Technology view shows facts, not controls.
* The Diagnostics view keeps its own *Report a problem* button, because that is where the problem is seen.

## Sharing the code (proposal)

The two integrations are installed separately, so each carries its own copy of the shared building blocks
(`luxButton`, `settingsView`, `heading`, `full`). The canonical copy is kept in one place, the other is a copy, and a
test in each repository fails when the copy differs from the canonical file. A change is made once, then copied.
