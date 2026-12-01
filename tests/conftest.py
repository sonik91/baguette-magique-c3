"""Tests de l'intégration baguette_c3 (pytest-homeassistant-custom-component)."""

from __future__ import annotations

import base64

from homeassistant.core import HomeAssistant
from homeassistant.core_config import async_process_ha_core_config
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.baguette_c3.const import DOMAIN

HOST = "192.168.1.32"
WAND_ID = "1cdbd4c203b8"
WEBHOOK_ID = "testhook"
SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><path d="M1,1 L9,9"/></svg>'
URI = "data:image/svg+xml;base64," + base64.b64encode(SVG.encode()).decode()

STATUS = {
    "id": WAND_ID,
    "firmware": "0.2.0",
    "name": "baguette",
    "mode": "normal",
    "learnLabel": "geste",
    "battery": 3.85,
    "sleepMin": 15,
    "ip": HOST,
    "model": {"loaded": True, "labels": ["_autre", "lumos", "nox"], "params": 7380, "trained": "2026-12-02 00:04"},
}


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


@pytest.fixture(autouse=True)
def no_github(aioclient_mock):
    """Pas d'accès à GitHub : aucune release."""
    aioclient_mock.get("https://api.github.com/repos/sonik91/baguette-magique-c3/releases/latest", status=404)
    yield


@pytest.fixture
async def internal_url(hass: HomeAssistant):
    await async_process_ha_core_config(hass, {"internal_url": "http://192.168.1.20:8123"})


@pytest.fixture
def entry(hass: HomeAssistant) -> MockConfigEntry:
    e = MockConfigEntry(
        domain=DOMAIN, unique_id=WAND_ID, title="Baguette", data={"host": HOST, "webhook_id": WEBHOOK_ID}
    )
    e.add_to_hass(hass)
    return e
