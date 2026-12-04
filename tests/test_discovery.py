"""Finding hubs on the network (DHCP): new hubs get a discovery card, moved hubs are followed."""
from __future__ import annotations

import base64
import json
from unittest.mock import AsyncMock, patch

from homeassistant.config_entries import SOURCE_DHCP
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.cozify_hub_dev.api import hub_mac
from custom_components.cozify_hub_dev.const import (
    CONF_CLOUD_TOKEN,
    CONF_EMAIL,
    CONF_HOST,
    CONF_HUB_ID,
    CONF_HUB_KEY,
    DOMAIN,
)

HUB_V1 = "8312d664-09fb-11eb-bbf7-f8dc7a35d42b"  # real hub id format: node = MAC address
MAC = "F8:DC:7A:35:D4:2B"
OTHER_V1 = "8312d664-09fb-11eb-bbf7-f8dc7af65419"
CLOUD = "custom_components.cozify_hub_dev.config_flow.CozifyCloud"
FLOW = "custom_components.cozify_hub_dev.config_flow"


def _info(ip="192.168.255.16", mac=MAC, host="Cozify ZEN Smarthub"):
    return DhcpServiceInfo(ip=ip, hostname=host, macaddress=mac.replace(":", "").lower())


def _entry(hass, hub_id=HUB_V1, host="192.168.255.16", options=None):
    e = MockConfigEntry(
        domain=DOMAIN, unique_id=hub_id, title="Home",
        data={CONF_EMAIL: "a@example.com", CONF_CLOUD_TOKEN: "t", CONF_HUB_ID: hub_id, CONF_HUB_KEY: "k",
              CONF_HOST: host},
        options=options or {},
    )
    e.add_to_hass(hass)
    return e


def _jwt(**claims):
    body = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=")
    return f"h.{body}.s"


def test_hub_mac_from_id():
    assert hub_mac(HUB_V1) == "f8dc7a35d42b"
    assert hub_mac("99999999-0000-4000-8000-000000000000") is None  # not a v1 uuid
    assert hub_mac("not-a-uuid") is None and hub_mac(None) is None


async def test_known_hub_same_address_is_ignored(hass: HomeAssistant):
    _entry(hass)
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_DHCP}, data=_info())
    assert r["type"] == FlowResultType.ABORT and r["reason"] == "already_configured"


async def test_known_hub_new_address_is_followed(hass: HomeAssistant):
    entry = _entry(hass, host="192.168.255.99")
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_DHCP}, data=_info())
    assert r["reason"] == "already_configured"
    assert entry.data[CONF_HOST] == "192.168.255.16"


async def test_manual_address_is_replaced_too(hass: HomeAssistant):
    entry = _entry(hass, host="192.168.255.99", options={CONF_HOST: "192.168.255.98", "read_only": True})
    with patch("custom_components.cozify_hub_dev.async_setup_entry", return_value=True):
        await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_DHCP}, data=_info())
        await hass.async_block_till_done()
    assert entry.options[CONF_HOST] == "192.168.255.16" and entry.options["read_only"] is True


async def test_new_hub_shows_card_once_and_goes_straight_to_it(hass: HomeAssistant):
    _entry(hass, hub_id=OTHER_V1, host="192.168.255.17")  # another hub is already configured
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_DHCP}, data=_info())
    assert r["type"] == FlowResultType.FORM and r["step_id"] == "discovery_confirm"
    assert r["description_placeholders"] == {"name": "Cozify ZEN Smarthub", "host": "192.168.255.16"}
    again = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_DHCP}, data=_info())
    assert again["type"] == FlowResultType.ABORT and again["reason"] == "already_in_progress"

    with patch(CLOUD) as cloud_cls, patch(f"{FLOW}.HubClient") as client_cls, \
         patch(f"{FLOW}.find_local_host", AsyncMock()) as find, \
         patch("custom_components.cozify_hub_dev.async_setup_entry", return_value=True):
        cloud = cloud_cls.return_value
        cloud.request_login_code = AsyncMock()
        cloud.login = AsyncMock(return_value="TOKEN")
        cloud.hub_keys = AsyncMock(return_value={HUB_V1: _jwt(hub_name="Home"), "a" * 8 + "-0000-1000-8000-000000000001": "x"})
        client_cls.return_value.bootstrap = AsyncMock(return_value={"name": "Cozify Hub Home", "hubId": HUB_V1})
        client_cls.return_value.cloud_base = "https://api.cozify.fi/ui/0.2"
        r = await hass.config_entries.flow.async_configure(r["flow_id"], {})
        assert r["step_id"] == "user"
        r = await hass.config_entries.flow.async_configure(r["flow_id"], {CONF_EMAIL: "b@example.com"})
        r = await hass.config_entries.flow.async_configure(r["flow_id"], {"code": "123456"})
        assert r["step_id"] == "mode"  # the discovered hub was picked, no hub list
        r = await hass.config_entries.flow.async_configure(r["flow_id"], {"read_only": True})
    assert r["type"] == FlowResultType.CREATE_ENTRY
    assert r["result"].unique_id == HUB_V1 and r["data"][CONF_HOST] == "192.168.255.16"
    find.assert_not_awaited()  # the discovered address is used


async def test_hub_device_carries_its_mac(hass: HomeAssistant, entry, setup):
    from homeassistant.helpers import device_registry as dr

    from custom_components.cozify_hub_dev.entity import hub_device_kwargs

    class C:
        client = type("c", (), {"hub_id": HUB_V1, "name": "Hub", "version": "1"})()

    assert hub_device_kwargs(C())["connections"] == {(dr.CONNECTION_NETWORK_MAC, MAC.lower())}
