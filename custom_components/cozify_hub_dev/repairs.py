"""Repair flow for the beta test: intro, questions, then the ready-made email and the report file."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.components.repairs import RepairsFlow
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.selector import (
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
)

from . import beta
from .const import CONF_BETA_REPORTED


async def async_create_fix_flow(
    hass: HomeAssistant, issue_id: str, data: dict[str, str | int | float | None] | None
) -> RepairsFlow:
    return BetaTestFlow(str((data or {}).get("entry_id", "")))


class BetaTestFlow(RepairsFlow):
    def __init__(self, entry_id: str) -> None:
        self._entry_id = entry_id
        self._answers: dict[str, dict[str, str]] = {}
        self._notes = ""

    def _entry(self):
        entry = self.hass.config_entries.async_get_entry(self._entry_id)
        if entry is None or getattr(entry, "runtime_data", None) is None:
            return None
        return entry

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        # Home Assistant passes the issue data as user_input here: always go on to the intro form.
        return await self.async_step_intro()

    async def async_step_intro(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        entry = self._entry()
        if entry is None:
            return self.async_abort(reason="not_loaded")
        if user_input is not None:
            return await self.async_step_questions()
        return self.async_show_form(
            step_id="intro", data_schema=vol.Schema({}), description_placeholders=beta.placeholders(self.hass, entry)
        )

    async def async_step_questions(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        entry = self._entry()
        if entry is None:
            return self.async_abort(reason="not_loaded")
        asked = beta.questions_for(entry.runtime_data)
        if user_input is not None:
            self._answers = {
                fam: {q: user_input.get(f"{fam}_{q}", beta.NOT_TESTED) for q in qs} for fam, qs in asked.items()
            }
            self._notes = user_input.get("notes") or ""
            return await self._async_show_send(entry)
        answer = SelectSelector(SelectSelectorConfig(
            options=list(beta.ANSWERS), mode=SelectSelectorMode.DROPDOWN, translation_key="beta_answer"))
        schema: dict[Any, Any] = {
            vol.Required(f"{fam}_{q}", default=self._answers.get(fam, {}).get(q, beta.NOT_TESTED)): answer
            for fam, qs in asked.items() for q in qs
        }
        schema[vol.Optional("notes", default=self._notes)] = TextSelector(TextSelectorConfig(multiline=True))
        return self.async_show_form(
            step_id="questions", data_schema=vol.Schema(schema),
            description_placeholders=beta.placeholders(self.hass, entry),
        )

    async def _async_show_send(self, entry) -> FlowResult:
        report = beta.build_report(self.hass, entry, self._answers, self._notes)
        beta.store_report(self.hass, entry.entry_id, report)
        download = beta.download_path(self.hass, entry.entry_id)
        holders = {
            **beta.placeholders(self.hass, entry),
            "mailto": beta.mailto_url(report, self.hass.config.language),
        }
        if download:
            holders["download"] = download
        # Without a web server there is no file to link to: a variant of the step leaves that line out.
        return self.async_show_form(
            step_id="send" if download else "send_without_file",
            data_schema=vol.Schema({}), description_placeholders=holders,
        )

    async def async_step_send(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        return await self._async_finish(user_input)

    async def async_step_send_without_file(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        return await self._async_finish(user_input)

    async def _async_finish(self, user_input: dict[str, Any] | None) -> FlowResult:
        entry = self._entry()
        if entry is None:
            return self.async_abort(reason="not_loaded")
        if user_input is None:  # not submitted yet (for example the dialog was reopened on this step)
            return await self._async_show_send(entry)
        # The update listener ignores this key, so the integration is not reloaded.
        self.hass.config_entries.async_update_entry(
            entry, options={**entry.options, CONF_BETA_REPORTED: beta.integration_version(self.hass)}
        )
        beta.forget_report(self.hass, entry.entry_id)
        return self.async_create_entry(data={})
