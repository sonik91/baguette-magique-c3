"""Libellé du geste à enregistrer en mode apprentissage."""

from __future__ import annotations

from homeassistant.components.text import TextEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import WandConfigEntry
from .api import WandError
from .entity import WandEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: WandConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([LearnLabelText(entry.runtime_data, "learn_label")])


class LearnLabelText(WandEntity, TextEntity):
    """Gardé par Home Assistant ; envoyé à la baguette à l'activation de l'apprentissage."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_min = 1
    _attr_native_max = 32
    _attr_pattern = r"[A-Za-z0-9_\-]+"

    @property
    def native_value(self) -> str:
        return self.wand.learn_label

    async def async_set_value(self, value: str) -> None:
        self.wand.async_set_learn_label(value)
        if self.wand.awake and self.wand.learning:
            try:  # déjà en apprentissage : nouveau libellé tout de suite
                await self.wand.async_set_learning(True)
            except WandError:
                pass
