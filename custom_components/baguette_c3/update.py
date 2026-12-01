"""Mise à jour du firmware depuis les releases GitHub, installée par Wi-Fi."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

import aiohttp
from homeassistant.components.update import UpdateDeviceClass, UpdateEntity, UpdateEntityFeature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_time_interval

from . import WandConfigEntry
from .api import WandError
from .const import FIRMWARE_ASSET, GITHUB_REPO
from .entity import WandEntity

_LOGGER = logging.getLogger(__name__)
CHECK_EVERY = timedelta(hours=6)


async def async_setup_entry(
    hass: HomeAssistant, entry: WandConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([FirmwareUpdate(entry.runtime_data, "firmware")])


def _version(tag: str | None) -> str | None:
    return tag.lstrip("vV") if tag else None


class FirmwareUpdate(WandEntity, UpdateEntity):
    _attr_device_class = UpdateDeviceClass.FIRMWARE
    _attr_supported_features = UpdateEntityFeature.INSTALL | UpdateEntityFeature.RELEASE_NOTES
    _attr_title = "Firmware de la baguette"

    def __init__(self, wand, key: str) -> None:
        super().__init__(wand, key)
        self._release: dict[str, Any] | None = None

    @property
    def installed_version(self) -> str | None:
        return self.wand.firmware

    @property
    def latest_version(self) -> str | None:
        return _version((self._release or {}).get("tag_name")) or self.installed_version

    @property
    def release_url(self) -> str | None:
        return (self._release or {}).get("html_url")

    async def async_release_notes(self) -> str | None:
        return (self._release or {}).get("body")

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(async_track_time_interval(self.hass, self._check, CHECK_EVERY))
        self.hass.async_create_task(self._check())

    async def _check(self, _now=None) -> None:
        session = async_get_clientsession(self.hass)
        try:
            async with session.get(
                f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest",
                headers={"Accept": "application/vnd.github+json"},
                timeout=aiohttp.ClientTimeout(total=20),
            ) as resp:
                if resp.status != 200:
                    _LOGGER.debug("Releases GitHub : HTTP %s", resp.status)
                    return
                self._release = await resp.json()
        except (aiohttp.ClientError, TimeoutError) as err:
            _LOGGER.debug("Releases GitHub injoignables : %s", err)
            return
        self.async_write_ha_state()

    def _asset_url(self) -> str | None:
        for asset in (self._release or {}).get("assets", []):
            if asset.get("name") == FIRMWARE_ASSET:
                return asset.get("browser_download_url")
        return None

    async def async_install(self, version: str | None, backup: bool, **kwargs: Any) -> None:
        if not self.wand.awake:
            raise HomeAssistantError("La baguette dort : secoue-la, puis relance la mise à jour")
        url = self._asset_url()
        if not url:
            raise HomeAssistantError(f"Pas de {FIRMWARE_ASSET} dans la dernière release")
        session = async_get_clientsession(self.hass)
        try:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=120)) as resp:
                resp.raise_for_status()
                data = await resp.read()
        except (aiohttp.ClientError, TimeoutError) as err:
            raise HomeAssistantError(f"Téléchargement impossible : {err}") from err
        try:
            await self.wand.client.upload_firmware(data)
        except WandError as err:
            raise HomeAssistantError(f"Envoi à la baguette impossible : {err}") from err
        # elle redémarre puis renvoie son état (nouvelle version) sur le webhook
        self.wand.status["firmware"] = self.latest_version
        self.async_write_ha_state()
