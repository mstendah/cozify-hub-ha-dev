"""Button on the hub device that brings the beta test report back."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import beta
from .const import SIGNAL_NEW_DEVICES
from .coordinator import CozifyCoordinator
from .entity import CozifyHubEntity


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator: CozifyCoordinator = entry.runtime_data
    added = False

    @callback
    def _add(_ids: set[str] | None = None) -> None:
        nonlocal added
        if added or not beta.BETA_PROGRAM or not beta.families(coordinator):
            return
        added = True
        async_add_entities([BetaReportButton(entry, coordinator)])

    _add()
    entry.async_on_unload(
        async_dispatcher_connect(hass, SIGNAL_NEW_DEVICES.format(coordinator.client.hub_id), _add)
    )


class BetaReportButton(CozifyHubEntity, ButtonEntity):
    """Creates the repair issue again, also after a report was sent."""

    _attr_translation_key = "beta_report"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, entry: ConfigEntry, coordinator: CozifyCoordinator) -> None:
        super().__init__(coordinator, "beta_report")
        self._entry = entry

    async def async_press(self) -> None:
        beta.async_sync_issue(self.hass, self._entry, force=True)
