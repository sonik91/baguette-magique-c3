"""Entité événement « sort » : un événement par sort lancé, de type = nom du sort."""

from __future__ import annotations

from homeassistant.components.event import EventEntity
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import WandConfigEntry
from .const import EVENT_SPELL
from .entity import WandEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: WandConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([SpellEvent(entry.runtime_data, "spell")])


class SpellEvent(WandEntity, EventEntity):
    def __init__(self, wand, key: str) -> None:
        super().__init__(wand, key)
        self._extra: set[str] = set()  # sorts lancés absents du catalogue (catalogue pas encore reçu)

    @property
    def event_types(self) -> list[str]:
        return sorted(set(self.wand.spells) | self._extra)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self.hass.bus.async_listen(EVENT_SPELL, self._on_spell))

    @callback
    def _on_spell(self, event: Event) -> None:
        if event.data.get("wand_id") != self.wand.id:
            return
        spell = event.data["spell"]
        if spell not in self.wand.catalog:
            self._extra.add(spell)
        self._trigger_event(spell, {k: event.data.get(k) for k in ("confidence", "aimed", "pitch")})
        self.async_write_ha_state()
