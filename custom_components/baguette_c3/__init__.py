"""Baguette magique C3 : sorts, dessins, état et commandes dans Home Assistant.

La baguette pousse ses messages sur un webhook propre à chaque baguette ; l'intégration le
programme elle-même dans la baguette (découverte zeroconf, puis à chaque réveil si besoin).
"""

from __future__ import annotations

from json import JSONDecodeError
import logging

from aiohttp import web
from homeassistant.components import webhook
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr

from .const import CONF_WEBHOOK_ID, DOMAIN, MANUFACTURER, MODEL, PLATFORMS
from .wand import Wand

_LOGGER = logging.getLogger(__name__)

type WandConfigEntry = ConfigEntry[Wand]


async def async_setup_entry(hass: HomeAssistant, entry: WandConfigEntry) -> bool:
    wand = Wand(hass, entry)
    await wand.async_load()
    entry.runtime_data = wand

    dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, wand.id)},
        connections={(dr.CONNECTION_NETWORK_MAC, dr.format_mac(wand.id))} if len(wand.id) == 12 else set(),
        manufacturer=MANUFACTURER,
        model=MODEL,
        name=wand.name,
        sw_version=wand.firmware,
        configuration_url=wand.client.base,
    )

    async def handle_webhook(hass: HomeAssistant, webhook_id: str, request: web.Request) -> web.Response:
        try:
            msg = await request.json()
        except (JSONDecodeError, ValueError):
            return web.Response(status=400, text="JSON attendu")
        if not isinstance(msg, dict):
            return web.Response(status=400, text="objet JSON attendu")
        wand.async_handle_message(msg)
        return web.Response(status=200, text="ok")

    webhook.async_register(
        hass,
        DOMAIN,
        f"Baguette {wand.name}",
        entry.data[CONF_WEBHOOK_ID],
        handle_webhook,
        local_only=True,
        allowed_methods=["POST"],
    )
    entry.async_on_unload(lambda: webhook.async_unregister(hass, entry.data[CONF_WEBHOOK_ID]))
    entry.async_on_unload(wand.async_unload)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Relie la baguette à ce webhook si elle est réveillée ; sinon ce sera au prochain réveil
    # (la découverte zeroconf la revoit à chaque réveil).
    entry.async_create_background_task(hass, wand.async_push_webhook(), "baguette_c3_webhook")
    return True


async def async_unload_entry(hass: HomeAssistant, entry: WandConfigEntry) -> bool:
    await entry.runtime_data.async_flush()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
