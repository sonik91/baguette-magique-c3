"""Mode apprentissage (baguette réveillée seulement)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import WandConfigEntry
from .api import WandError
from .entity import AwakeOnlyEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: WandConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([LearningSwitch(entry.runtime_data, "learning")])


class LearningSwitch(AwakeOnlyEntity, SwitchEntity):
    @property
    def is_on(self) -> bool:
        return self.wand.learning

    async def _set(self, on: bool) -> None:
        try:
            await self.wand.async_set_learning(on)
        except WandError as err:
            raise HomeAssistantError(f"Baguette injoignable : secoue-la pour la réveiller ({err})") from err

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._set(False)
