"""Client HTTP de la baguette (API locale, voir README du dépôt)."""

from __future__ import annotations

from typing import Any

import aiohttp


class WandError(Exception):
    """La baguette ne répond pas ou refuse la requête."""


class WandAsleep(WandError):
    """Injoignable : elle dort sans doute (secouer pour la réveiller)."""


class WandClient:
    """Requêtes vers http://<hôte>/api/... ; la baguette ne répond que réveillée."""

    def __init__(self, session: aiohttp.ClientSession, host: str, password: str | None = None) -> None:
        self._session = session
        self.host = host
        self._auth = aiohttp.BasicAuth("admin", password) if password else None

    @property
    def base(self) -> str:
        host = self.host
        if ":" in host and not host.startswith("["):  # IPv6
            host = f"[{host}]"
        return f"http://{host}"

    async def _request(self, method: str, path: str, timeout: float = 6, **kwargs: Any) -> Any:
        try:
            async with self._session.request(
                method, self.base + path, auth=self._auth, timeout=aiohttp.ClientTimeout(total=timeout), **kwargs
            ) as resp:
                if resp.status == 401:
                    raise WandError("mot de passe d'administration refusé")
                if resp.status >= 400:
                    raise WandError(f"{path} : HTTP {resp.status} {await resp.text()}")
                if resp.status == 204:
                    return None
                return await resp.json(content_type=None)
        except (TimeoutError, aiohttp.ClientConnectionError) as err:
            raise WandAsleep(f"baguette injoignable ({self.host})") from err
        except aiohttp.ClientError as err:
            raise WandError(str(err)) from err

    async def status(self) -> dict[str, Any]:
        return await self._request("GET", "/api/status")

    async def spells(self) -> dict[str, str]:
        return await self._request("GET", "/api/spells")

    async def set_webhook(self, url: str) -> dict[str, Any]:
        return await self._request("POST", "/api/webhook", json={"url": url})

    async def set_mode(self, mode: str, label: str | None = None) -> dict[str, Any]:
        body: dict[str, Any] = {"mode": mode}
        if label:
            body["label"] = label
        return await self._request("POST", "/api/mode", json=body)

    async def sleep(self) -> None:
        await self._request("POST", "/api/sleep", json={})

    async def led_test(self) -> None:
        await self._request("POST", "/api/led", json={})

    async def upload_firmware(self, data: bytes) -> None:
        form = aiohttp.FormData()
        form.add_field("file", data, filename="firmware.bin", content_type="application/octet-stream")
        await self._request("POST", "/api/update", timeout=180, data=form)
