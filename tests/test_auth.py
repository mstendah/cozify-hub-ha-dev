"""Credential upkeep: a rejected HubKey is renewed from the cloud before asking to sign in again."""
from __future__ import annotations

import base64
import json
from datetime import timedelta
from unittest.mock import AsyncMock, patch

from homeassistant.config_entries import SOURCE_REAUTH
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.cozify_hub_dev.api import AuthError
from custom_components.cozify_hub_dev.const import CONF_HUB_KEY, DOMAIN
from custom_components.cozify_hub_dev.device_trigger import _labels
from custom_components.cozify_hub_dev.diagnostics import _expiry, async_get_config_entry_diagnostics

from .conftest import HUB_ID

HUB_KEYS = "custom_components.cozify_hub_dev.coordinator.CozifyCloud.hub_keys"


def _reject(hub, valid: set[str]):
    original = hub.call

    async def call(method, path, **kw):
        if path == "/hub/poll" and hub.hub_key not in valid:
            raise AuthError("Authentication failed.")
        return await original(method, path, **kw)

    hub.call = call


async def _poll(hass, seconds):
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=seconds))
    await hass.async_block_till_done()


def _reauth_flows(hass):
    return [f for f in hass.config_entries.flow.async_progress() if f["context"].get("source") == SOURCE_REAUTH]


async def test_rejected_hub_key_is_renewed(hass: HomeAssistant, entry, setup):
    _reject(setup, {"k2"})
    with patch(HUB_KEYS, AsyncMock(return_value={HUB_ID: "k2"})) as keys:
        await _poll(hass, 10)
    keys.assert_awaited_once()
    assert setup.hub_key == "k2" and entry.data[CONF_HUB_KEY] == "k2"
    assert not _reauth_flows(hass)
    assert entry.runtime_data.last_update_success


async def test_single_hiccup_does_not_ask_to_sign_in(hass: HomeAssistant, entry, setup):
    failures = {"n": 1}
    original = setup.call

    async def call(method, path, **kw):
        if path == "/hub/poll" and failures["n"]:
            failures["n"] -= 1
            raise AuthError("Authentication failed.")
        return await original(method, path, **kw)

    setup.call = call
    with patch(HUB_KEYS, AsyncMock(return_value={HUB_ID: "k"})):
        await _poll(hass, 10)
    assert not _reauth_flows(hass)
    assert entry.data[CONF_HUB_KEY] == "k"


async def test_persistent_rejection_asks_to_sign_in(hass: HomeAssistant, entry, setup):
    _reject(setup, set())
    with patch(HUB_KEYS, AsyncMock(side_effect=AuthError("token"))):
        for i in range(3):
            await _poll(hass, 10 * (i + 1))
            if i < 2:
                assert not _reauth_flows(hass)
    assert _reauth_flows(hass)


def test_same_named_objects_get_an_id_suffix():
    labels = dict(_labels({"abcd-1": "Notify", "ef01-2": "Notify", "1111": "Fridge"}))
    assert labels == {"abcd-1": "Notify (abcd)", "ef01-2": "Notify (ef01)", "1111": "Fridge"}


def _jwt(payload):
    body = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")
    return f"eyJhbGciOiJub25lIn0.{body}.sig"


async def test_diagnostics_show_expiry_not_secrets(hass: HomeAssistant, entry, setup):
    assert _expiry(_jwt({"exp": 1767225600})) == "2026-01-01T00:00:00+00:00"
    assert _expiry(_jwt({})) == "no expiry claim"
    assert _expiry(None) is None
    setup.cloud_token = _jwt({"exp": 1767225600})
    diag = await async_get_config_entry_diagnostics(hass, entry)
    assert diag["auth"]["cloud_token_expires"] == "2026-01-01T00:00:00+00:00"
    assert "k" not in json.dumps(diag["auth"]) or diag["auth"]["hub_key_expires"] == "no expiry claim"
    assert diag["entry"][CONF_HUB_KEY] == "**REDACTED**"
    assert DOMAIN


async def test_renewed_cloud_token_also_renews_hub_key(hass: HomeAssistant, entry, setup):
    import time

    setup.cloud_token = _jwt({"exp": time.time() + 3600})  # inside the refresh margin
    with (
        patch("custom_components.cozify_hub_dev.coordinator.CozifyCloud.refresh", AsyncMock(return_value="newtok")),
        patch(HUB_KEYS, AsyncMock(return_value={HUB_ID: "k3"})) as keys,
    ):
        await _poll(hass, 10)
    keys.assert_awaited_once_with("newtok")
    assert entry.data["cloud_token"] == "newtok" and entry.data[CONF_HUB_KEY] == "k3"



async def test_hub_key_is_renewed_before_it_expires(hass: HomeAssistant, entry, setup):
    import time

    setup.cloud_token = _jwt({"exp": time.time() + 28 * 86400})  # session still long valid
    setup.hub_key = _jwt({"exp": time.time() + 13 * 86400})  # key from an older session
    fresh = _jwt({"exp": time.time() + 28 * 86400})
    with patch(HUB_KEYS, AsyncMock(return_value={HUB_ID: fresh})) as keys:
        await _poll(hass, 10)
        await _poll(hass, 20)  # renewed once, not on every poll
    keys.assert_awaited_once()
    assert setup.hub_key == fresh and entry.data[CONF_HUB_KEY] == fresh
