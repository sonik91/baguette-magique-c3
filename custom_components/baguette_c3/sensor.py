"""Capteurs : dernier sort (avec son dessin), batterie, modèle, dernier contact."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfElectricPotential
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import WandConfigEntry
from .entity import WandEntity

# Tension -> charge d'une 18650 au repos (courbe Li-ion typique)
_CURVE = [
    (3.30, 0),
    (3.50, 5),
    (3.60, 12),
    (3.70, 30),
    (3.75, 42),
    (3.80, 52),
    (3.85, 61),
    (3.90, 70),
    (3.95, 77),
    (4.00, 84),
    (4.10, 94),
    (4.20, 100),
]


def battery_percent(v: float | None) -> int | None:
    if not v:
        return None
    if v <= _CURVE[0][0]:
        return 0
    for (v0, p0), (v1, p1) in zip(_CURVE, _CURVE[1:], strict=False):
        if v <= v1:
            return round(p0 + (p1 - p0) * (v - v0) / (v1 - v0))
    return 100


async def async_setup_entry(
    hass: HomeAssistant, entry: WandConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    wand = entry.runtime_data
    async_add_entities(
        [
            LastSpellSensor(wand, "last_spell"),
            BatteryVoltageSensor(wand, "battery_voltage"),
            BatteryLevelSensor(wand, "battery_level"),
            ModelSensor(wand, "model"),
            LastSeenSensor(wand, "last_seen"),
        ]
    )


class LastSpellSensor(WandEntity, SensorEntity):
    @property
    def native_value(self) -> str | None:
        return (self.wand.last_spell or {}).get("spell")

    @property
    def entity_picture(self) -> str | None:
        spell = self.native_value
        return self.wand.catalog.get(spell) if spell else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        s = self.wand.last_spell or {}
        conf = s.get("confidence")
        return {
            "confidence": round(conf * 100) if isinstance(conf, (int, float)) else None,
            "aimed": s.get("aimed"),
            "pitch": s.get("pitch"),
            "cast_at": s.get("at"),
        }


class BatteryVoltageSensor(WandEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.VOLTAGE
    _attr_native_unit_of_measurement = UnitOfElectricPotential.VOLT
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 2
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self) -> float | None:
        return self.wand.status.get("battery") or None


class BatteryLevelSensor(WandEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self) -> int | None:
        return battery_percent(self.wand.status.get("battery"))


class ModelSensor(WandEntity, SensorEntity):
    """Nombre de sorts reconnus par le modèle chargé dans la baguette."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self) -> int | None:
        model = self.wand.status.get("model") or {}
        if not model.get("loaded"):
            return None if not self.wand.status else 0
        return len([l for l in model.get("labels", []) if not str(l).startswith("_")])

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        model = self.wand.status.get("model") or {}
        return {"labels": model.get("labels"), "trained": model.get("trained"), "parameters": model.get("params")}


class LastSeenSensor(WandEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self) -> datetime | None:
        if self.wand.last_seen:
            return self.wand.last_seen
        at = (self.wand.last_spell or {}).get("at")
        return dt_util.parse_datetime(at) if at else None
