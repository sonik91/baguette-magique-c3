"""Une image par sort : le dessin du geste (galerie). Ajoutées et retirées avec le catalogue."""

from __future__ import annotations

from homeassistant.components.image import ImageEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import WandConfigEntry
from .entity import WandEntity
from .wand import Wand, svg_bytes


async def async_setup_entry(
    hass: HomeAssistant, entry: WandConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    wand = entry.runtime_data
    shown: dict[str, SpellImage] = {}

    @callback
    def sync() -> None:
        reg = er.async_get(hass)
        # sorts retirés du catalogue : entités supprimées
        for spell in [s for s in shown if s not in wand.catalog]:
            ent = shown.pop(spell)
            if ent.entity_id and reg.async_get(ent.entity_id):
                reg.async_remove(ent.entity_id)
        # restes d'une session précédente (sort supprimé pendant que HA était arrêté)
        prefix = f"{wand.id}_spell_image_"
        for e in er.async_entries_for_config_entry(reg, entry.entry_id):
            if e.domain == "image" and e.unique_id.startswith(prefix):
                if e.unique_id[len(prefix) :] not in wand.catalog:
                    reg.async_remove(e.entity_id)
        new = [SpellImage(hass, wand, s) for s in wand.spells if s not in shown]
        for ent in new:
            shown[ent.spell] = ent
        if new:
            async_add_entities(new)
        for ent in shown.values():
            if ent.hass and ent.refresh():
                ent.async_write_ha_state()

    sync()
    entry.async_on_unload(wand.async_add_catalog_listener(sync))


class SpellImage(WandEntity, ImageEntity):
    _attr_content_type = "image/svg+xml"
    _attr_translation_key = "spell_image"

    def __init__(self, hass: HomeAssistant, wand: Wand, spell: str) -> None:
        WandEntity.__init__(self, wand, f"spell_image_{spell}")
        ImageEntity.__init__(self, hass)
        self._attr_translation_key = "spell_image"
        self._attr_translation_placeholders = {"spell": spell}
        self.spell = spell
        self._data = wand.catalog.get(spell, "")
        self._attr_image_last_updated = dt_util.utcnow()

    def refresh(self) -> bool:
        """Dessin modifié (nouvel entraînement) ?"""
        data = self.wand.catalog.get(self.spell, "")
        if data == self._data:
            return False
        self._data = data
        self._attr_image_last_updated = dt_util.utcnow()
        return True

    async def async_image(self) -> bytes | None:
        return svg_bytes(self._data)

    @property
    def extra_state_attributes(self) -> dict[str, str]:
        return {"spell": self.spell}
