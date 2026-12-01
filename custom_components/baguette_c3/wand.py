"""État de la baguette, tenu à jour par les messages qu'elle pousse sur le webhook.

La baguette dort presque tout le temps : Home Assistant ne l'interroge pas. À chaque réveil
elle envoie son état ("status"), puis son catalogue de sorts ("catalog", avec les dessins),
chaque sort lancé ("spell") et, juste avant de se rendormir, "sleep". Tout est gardé sur
disque pour que les entités restent remplies pendant qu'elle dort et après un redémarrage.
"""

from __future__ import annotations

import base64
from collections.abc import Callable
from datetime import datetime
import logging
from typing import Any

from homeassistant.components import webhook
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.network import NoURLAvailableError
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .api import WandClient, WandError
from .const import (
    CONF_WEBHOOK_ID,
    DEFAULT_LEARN_LABEL,
    DEFAULT_SLEEP_MIN,
    DOMAIN,
    EVENT_SPELL,
    SLEEP_GRACE_S,
)

_LOGGER = logging.getLogger(__name__)

STORE_VERSION = 1
SVG_PREFIX = "data:image/svg+xml;base64,"


def svg_bytes(data_uri: str) -> bytes | None:
    """data:image/svg+xml;base64,... -> octets SVG."""
    if not data_uri.startswith(SVG_PREFIX):
        return None
    try:
        return base64.b64decode(data_uri[len(SVG_PREFIX) :])
    except ValueError:
        return None


class Wand:
    """Une baguette (une entrée de configuration)."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.id: str = entry.unique_id or entry.entry_id
        self.client = WandClient(async_get_clientsession(hass), entry.data["host"])
        self._store: Store[dict[str, Any]] = Store(hass, STORE_VERSION, f"{DOMAIN}.{self.id}")
        self.status: dict[str, Any] = {}
        self.catalog: dict[str, str] = {}
        self.last_spell: dict[str, Any] | None = None
        self.learn_label: str = DEFAULT_LEARN_LABEL
        self.awake = False
        self.last_seen: datetime | None = None
        self.webhook_ok = False
        self._listeners: list[Callable[[], None]] = []
        self._catalog_listeners: list[Callable[[], None]] = []
        self._sleep_timer: CALLBACK_TYPE | None = None

    # ------------------------------------------------------------ cycle de vie
    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        self.status = data.get("status", {})
        self.catalog = data.get("catalog", {})
        self.last_spell = data.get("last_spell")
        self.learn_label = data.get("learn_label", DEFAULT_LEARN_LABEL)

    @callback
    def _data(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "catalog": self.catalog,
            "last_spell": self.last_spell,
            "learn_label": self.learn_label,
        }

    @callback
    def _save(self) -> None:
        self._store.async_delay_save(self._data, 2)

    async def async_flush(self) -> None:
        await self._store.async_save(self._data())

    @callback
    def async_unload(self) -> None:
        if self._sleep_timer:
            self._sleep_timer()
            self._sleep_timer = None

    # ------------------------------------------------------------ abonnements des entités
    @callback
    def async_add_listener(self, cb: Callable[[], None]) -> CALLBACK_TYPE:
        self._listeners.append(cb)
        return lambda: self._listeners.remove(cb)

    @callback
    def async_add_catalog_listener(self, cb: Callable[[], None]) -> CALLBACK_TYPE:
        self._catalog_listeners.append(cb)
        return lambda: self._catalog_listeners.remove(cb)

    @callback
    def _notify(self, catalog: bool = False) -> None:
        if catalog:
            for cb in list(self._catalog_listeners):
                cb()
        for cb in list(self._listeners):
            cb()

    # ------------------------------------------------------------ propriétés utiles
    @property
    def name(self) -> str:
        return self.status.get("name") or self.entry.title

    @property
    def firmware(self) -> str | None:
        return self.status.get("firmware")

    @property
    def spells(self) -> list[str]:
        return sorted(self.catalog)

    @property
    def learning(self) -> bool:
        return self.status.get("mode") == "learning"

    @property
    def device_id(self) -> str | None:
        dev = dr.async_get(self.hass).async_get_device(identifiers={(DOMAIN, self.id)})
        return dev.id if dev else None

    # ------------------------------------------------------------ webhook
    def webhook_url(self) -> str:
        return webhook.async_generate_url(
            self.hass, self.entry.data[CONF_WEBHOOK_ID], allow_internal=True, prefer_external=False, allow_ip=True
        )

    async def async_push_webhook(self) -> bool:
        """Programme le webhook de Home Assistant dans la baguette (si elle est réveillée)."""
        try:
            url = self.webhook_url()
        except NoURLAvailableError:
            _LOGGER.warning("Adresse locale de Home Assistant inconnue : réglez-la dans Paramètres > Réseau")
            return False
        try:
            status = await self.client.set_webhook(url)
        except WandError as err:
            _LOGGER.debug("Webhook non programmé (%s) : nouvel essai au prochain réveil", err)
            return False
        self.webhook_ok = True
        self._handle_status(status)
        _LOGGER.info("Baguette %s reliée à %s", self.id, url)
        return True

    @callback
    def async_handle_message(self, msg: dict[str, Any]) -> None:
        """Message poussé par la baguette sur le webhook."""
        if msg.get("id") and msg["id"] != self.id:
            _LOGGER.warning("Message d'une autre baguette (%s) ignoré", msg.get("id"))
            return
        self.webhook_ok = True
        event = msg.get("event")
        if event == "sleep":
            self._set_asleep()
            if (v := msg.get("battery")) is not None:
                self.status["battery"] = v
                self._save()
            self._notify()
            return
        self._seen()
        if event == "status":
            self._handle_status(msg.get("status") or {})
        elif event == "catalog":
            self._handle_catalog(msg.get("spells") or {})
        elif event == "spell":
            self._handle_spell(msg)
        else:
            self._notify()

    @callback
    def _handle_status(self, status: dict[str, Any]) -> None:
        if not status:
            return
        self.status = status
        dev = dr.async_get(self.hass).async_get_device(identifiers={(DOMAIN, self.id)})
        if dev and status.get("firmware") and dev.sw_version != status["firmware"]:
            dr.async_get(self.hass).async_update_device(dev.id, sw_version=status["firmware"])
        self._save()
        self._notify()

    @callback
    def _handle_catalog(self, spells: dict[str, Any]) -> None:
        catalog = {str(k): str(v) for k, v in spells.items() if isinstance(v, str)}
        changed = catalog != self.catalog
        self.catalog = catalog
        self._save()
        self._notify(catalog=changed)

    @callback
    def _handle_spell(self, msg: dict[str, Any]) -> None:
        spell = str(msg.get("spell", ""))
        if not spell:
            return
        self.last_spell = {
            "spell": spell,
            "confidence": msg.get("confidence"),
            "aimed": msg.get("aimed"),
            "pitch": msg.get("pitch"),
            "at": dt_util.utcnow().isoformat(),
        }
        if (v := msg.get("battery")) is not None:
            self.status["battery"] = v
        self._save()
        self.hass.bus.async_fire(
            EVENT_SPELL,
            {
                "device_id": self.device_id,
                "wand_id": self.id,
                "spell": spell,
                "confidence": msg.get("confidence"),
                "aimed": msg.get("aimed"),
                "pitch": msg.get("pitch"),
            },
        )
        self._notify()

    # ------------------------------------------------------------ éveillée / endormie
    @callback
    def _seen(self) -> None:
        self.last_seen = dt_util.utcnow()
        self.awake = True
        if self._sleep_timer:
            self._sleep_timer()
        delay = int(self.status.get("sleepMin") or DEFAULT_SLEEP_MIN) * 60 + SLEEP_GRACE_S
        self._sleep_timer = async_call_later(self.hass, delay, self._timeout)

    @callback
    def _timeout(self, _now: datetime) -> None:
        self._sleep_timer = None
        self._set_asleep()
        self._notify()

    @callback
    def _set_asleep(self) -> None:
        self.awake = False
        if self._sleep_timer:
            self._sleep_timer()
            self._sleep_timer = None

    @callback
    def async_mark_awake(self) -> None:
        """Vue réveillée autrement (découverte, réponse à une requête)."""
        self._seen()
        self._notify()

    # ------------------------------------------------------------ apprentissage
    @callback
    def async_set_learn_label(self, label: str) -> None:
        self.learn_label = label
        self._save()
        self._notify()

    async def async_set_learning(self, on: bool) -> None:
        status = await self.client.set_mode("learning" if on else "normal", self.learn_label if on else None)
        self._seen()
        self._handle_status(status)
