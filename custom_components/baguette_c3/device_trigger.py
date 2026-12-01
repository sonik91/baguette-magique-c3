"""Déclencheurs d'appareil : « <sort> lancé », un par sort du catalogue, plus « un sort lancé »."""

from __future__ import annotations

from typing import Any

from homeassistant.components.device_automation import DEVICE_TRIGGER_BASE_SCHEMA
from homeassistant.components.homeassistant.triggers import event as event_trigger
from homeassistant.const import CONF_DEVICE_ID, CONF_DOMAIN, CONF_PLATFORM, CONF_TYPE
from homeassistant.core import CALLBACK_TYPE, HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.trigger import TriggerActionType, TriggerInfo
from homeassistant.helpers.typing import ConfigType
import voluptuous as vol

from .const import DOMAIN, EVENT_SPELL

CONF_SUBTYPE = "subtype"
TYPE_SPELL = "spell_cast"
TYPE_ANY = "any_spell_cast"

TRIGGER_SCHEMA = DEVICE_TRIGGER_BASE_SCHEMA.extend(
    {vol.Required(CONF_TYPE): vol.In([TYPE_SPELL, TYPE_ANY]), vol.Optional(CONF_SUBTYPE): str}
)


def _spells(hass: HomeAssistant, device_id: str) -> list[str]:
    dev = dr.async_get(hass).async_get(device_id)
    if not dev:
        return []
    for entry_id in dev.config_entries:
        entry = hass.config_entries.async_get_entry(entry_id)
        if entry and entry.domain == DOMAIN and hasattr(entry, "runtime_data"):
            return entry.runtime_data.spells
    return []


async def async_get_triggers(hass: HomeAssistant, device_id: str) -> list[dict[str, Any]]:
    base = {CONF_PLATFORM: "device", CONF_DOMAIN: DOMAIN, CONF_DEVICE_ID: device_id}
    triggers = [{**base, CONF_TYPE: TYPE_ANY}]
    triggers += [{**base, CONF_TYPE: TYPE_SPELL, CONF_SUBTYPE: s} for s in _spells(hass, device_id)]
    return triggers


async def async_attach_trigger(
    hass: HomeAssistant, config: ConfigType, action: TriggerActionType, trigger_info: TriggerInfo
) -> CALLBACK_TYPE:
    data: dict[str, Any] = {CONF_DEVICE_ID: config[CONF_DEVICE_ID]}
    if config[CONF_TYPE] == TYPE_SPELL:
        data["spell"] = config[CONF_SUBTYPE]
    event_config = event_trigger.TRIGGER_SCHEMA(
        {
            event_trigger.CONF_PLATFORM: "event",
            event_trigger.CONF_EVENT_TYPE: EVENT_SPELL,
            event_trigger.CONF_EVENT_DATA: data,
        }
    )
    return await event_trigger.async_attach_trigger(hass, event_config, action, trigger_info, platform_type="device")
