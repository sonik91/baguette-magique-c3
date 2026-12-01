"""Boutons : mise en veille, test de la LED."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import WandConfigEntry
from .api import WandAsleep, WandError
from .entity import AwakeOnlyEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: WandConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    wand = entry.runtime_data
    async_add_entities([SleepButton(wand, "sleep"), LedTestButton(wand, "led_test")])


class SleepButton(AwakeOnlyEntity, ButtonEntity):
    async def async_press(self) -> None:
        try:
            await self.wand.client.sleep()
        except WandAsleep:
            pass  # la réponse se perd parfois : elle s'endort pendant la requête
        except WandError as err:
            raise HomeAssistantError(str(err)) from err
        self.wand.async_handle_message({"event": "sleep"})


class LedTestButton(AwakeOnlyEntity, ButtonEntity):
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    async def async_press(self) -> None:
        try:
            await self.wand.client.led_test()
        except WandError as err:
            raise HomeAssistantError(f"Baguette injoignable : secoue-la pour la réveiller ({err})") from err
