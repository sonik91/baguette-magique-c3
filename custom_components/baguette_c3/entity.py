"""Base commune des entités de la baguette."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN
from .wand import Wand


class WandEntity(Entity):
    """Entité rattachée à l'appareil « baguette », mise à jour par les messages du webhook."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, wand: Wand, key: str) -> None:
        self.wand = wand
        self._attr_unique_id = f"{wand.id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, wand.id)})

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.wand.async_add_listener(self._handle_update))

    def _handle_update(self) -> None:
        self.async_write_ha_state()


class AwakeOnlyEntity(WandEntity):
    """Commande qui n'a de sens que baguette réveillée (elle n'écoute pas en veille)."""

    @property
    def available(self) -> bool:
        return self.wand.awake
