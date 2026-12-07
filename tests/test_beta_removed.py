"""The beta test programme of 0.5.8 to 0.6.0 is gone: no repair issue, no button, and its leftovers are cleaned up."""
from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir

from custom_components.cozify_hub_dev import PLATFORMS, READ_ONLY_PLATFORMS
from custom_components.cozify_hub_dev.const import DOMAIN

from .conftest import HUB_ID

pytest_plugins = ["tests.test_controls"]       # the hub with curtains, valves and air conditioners (fixture ctl)


def _issues(hass):
    return [i for (domain, _), i in ir.async_get(hass).issues.items() if domain == DOMAIN]


def _buttons(hass):
    return [e for e in er.async_get(hass).entities.values() if e.platform == DOMAIN and e.domain == "button"]


async def test_no_button_and_no_repair_issue(hass: HomeAssistant, entry, ctl):
    assert entry.state.name == "LOADED"
    assert not _issues(hass) and not _buttons(hass)
    assert not hass.states.async_entity_ids("button")
    assert all(p.value != "button" for p in (*PLATFORMS, *READ_ONLY_PLATFORMS))


async def test_read_only_hub_has_neither(hass: HomeAssistant, ro_entry, ro_ctl):
    assert not _issues(hass) and not _buttons(hass)


async def test_old_beta_reported_option_does_not_break_setup(hass: HomeAssistant, entry, with_controls):
    hass.config_entries.async_update_entry(entry, options={"beta_reported": "0.6.0", "invert_covers": True})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state.name == "LOADED" and entry.options["beta_reported"] == "0.6.0"
    assert not _issues(hass) and not _buttons(hass)


async def test_leftover_issue_and_button_entity_are_removed_at_setup(hass: HomeAssistant, entry, with_controls):
    ir.async_create_issue(hass, DOMAIN, f"beta_test_{entry.entry_id}", is_fixable=True, is_persistent=True,
                          severity=ir.IssueSeverity.WARNING, translation_key="beta_test")
    ir.async_create_issue(hass, DOMAIN, "other_issue", is_fixable=False, severity=ir.IssueSeverity.WARNING,
                          translation_key="other_issue")
    registry = er.async_get(hass)
    old = registry.async_get_or_create("button", DOMAIN, f"{HUB_ID}_beta_report", config_entry=entry)
    other = registry.async_get_or_create("sensor", DOMAIN, f"{HUB_ID}_something_else", config_entry=entry)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert registry.async_get(old.entity_id) is None and not _buttons(hass)
    assert registry.async_get(other.entity_id) is not None                      # other entities are left alone
    assert [i.issue_id for i in _issues(hass)] == ["other_issue"]
    assert entry.state.name == "LOADED"
