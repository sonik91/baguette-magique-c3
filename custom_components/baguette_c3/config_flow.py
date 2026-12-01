"""Ajout d'une baguette : découverte automatique (zeroconf) ou adresse saisie."""

from __future__ import annotations

from typing import Any

from homeassistant.components import webhook
from homeassistant.config_entries import ConfigEntryState, ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo
import voluptuous as vol

from .api import WandClient, WandError
from .const import CONF_WEBHOOK_ID, DOMAIN


class BaguetteConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._host: str | None = None
        self._name: str = "baguette"

    async def async_step_zeroconf(self, discovery_info: ZeroconfServiceInfo) -> ConfigFlowResult:
        props = discovery_info.properties
        wand_id = str(props.get("id") or "").lower()
        if not wand_id:
            return self.async_abort(reason="not_a_wand")
        host = str(discovery_info.ip_address)
        await self.async_set_unique_id(wand_id)

        # Baguette déjà ajoutée : elle vient de se réveiller. Nouvelle adresse retenue, et
        # webhook reprogrammé s'il n'a pas encore pu l'être.
        entry = self.hass.config_entries.async_entry_for_domain_unique_id(DOMAIN, wand_id)
        if entry and entry.state is ConfigEntryState.LOADED and entry.data.get(CONF_HOST) == host:
            wand = entry.runtime_data
            wand.async_mark_awake()
            if not wand.webhook_ok:
                self.hass.async_create_task(wand.async_push_webhook())
        self._abort_if_unique_id_configured(updates={CONF_HOST: host})

        self._host = host
        self._name = str(props.get("name") or "baguette")
        self.context["title_placeholders"] = {"name": self._name}
        return await self.async_step_zeroconf_confirm()

    async def async_step_zeroconf_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self._create()
        self._set_confirm_only()
        return self.async_show_form(
            step_id="zeroconf_confirm", description_placeholders={"name": self._name, "host": self._host or ""}
        )

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            client = WandClient(async_get_clientsession(self.hass), host)
            try:
                status = await client.status()
            except WandError:
                errors["base"] = "cannot_connect"
            else:
                wand_id = str(status.get("id") or "").lower()
                if not wand_id:
                    return self.async_abort(reason="firmware_too_old")
                await self.async_set_unique_id(wand_id)
                self._abort_if_unique_id_configured(updates={CONF_HOST: host})
                self._host = host
                self._name = str(status.get("name") or "baguette")
                return self._create()
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_HOST, default="baguette.local"): str}),
            errors=errors,
        )

    def _create(self) -> ConfigFlowResult:
        return self.async_create_entry(
            title=self._name.capitalize(),
            data={CONF_HOST: self._host, CONF_WEBHOOK_ID: webhook.async_generate_id()},
        )
