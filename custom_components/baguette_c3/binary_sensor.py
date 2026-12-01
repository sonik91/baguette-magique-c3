"""Baguette réveillée ou endormie."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import WandConfigEntry
from .entity import WandEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: WandConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([AwakeSensor(entry.runtime_data, "awake")])


class AwakeSensor(WandEntity, BinarySensorEntity):
    @property
    def is_on(self) -> bool:
        return self.wand.awake
