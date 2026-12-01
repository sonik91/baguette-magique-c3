"""Ajout de la baguette : découverte zeroconf et adresse saisie."""

from ipaddress import ip_address

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

from custom_components.baguette_c3.const import DOMAIN

from .conftest import HOST, STATUS, WAND_ID


def _zc(host: str = HOST) -> ZeroconfServiceInfo:
    return ZeroconfServiceInfo(
        ip_address=ip_address(host),
        ip_addresses=[ip_address(host)],
        hostname="baguette.local.",
        name="baguette._baguette._tcp.local.",
        port=80,
        type="_baguette._tcp.local.",
        properties={"id": WAND_ID, "fw": "0.2.0", "name": "baguette"},
    )


async def test_zeroconf_creates_entry_and_links_webhook(hass: HomeAssistant, aioclient_mock, internal_url) -> None:
    aioclient_mock.post(f"http://{HOST}/api/webhook", json=STATUS)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_ZEROCONF}, data=_zc()
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "zeroconf_confirm"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == WAND_ID
    assert result["data"]["host"] == HOST
    await hass.async_block_till_done()
    posts = [c for c in aioclient_mock.mock_calls if str(c[1]).endswith("/api/webhook")]
    assert posts, "le webhook doit être programmé dans la baguette"
    url = posts[0][2]["url"]
    assert url.startswith("http://192.168.1.20:8123/api/webhook/")
    assert result["result"].runtime_data.webhook_ok


async def test_zeroconf_updates_host(hass: HomeAssistant, entry, aioclient_mock) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_ZEROCONF}, data=_zc("192.168.1.77")
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert entry.data["host"] == "192.168.1.77"


async def test_zeroconf_without_id_is_ignored(hass: HomeAssistant) -> None:
    info = _zc()
    info.properties.clear()
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_ZEROCONF}, data=info
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "not_a_wand"


async def test_user_step(hass: HomeAssistant, aioclient_mock, internal_url) -> None:
    aioclient_mock.get(f"http://{HOST}/api/status", json=STATUS)
    aioclient_mock.post(f"http://{HOST}/api/webhook", json=STATUS)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"host": HOST})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == WAND_ID
    await hass.async_block_till_done()


async def test_user_step_cannot_connect(hass: HomeAssistant, aioclient_mock) -> None:
    aioclient_mock.get(f"http://{HOST}/api/status", exc=TimeoutError)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"host": HOST})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}
