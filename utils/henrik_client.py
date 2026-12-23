import os
from urllib.parse import quote

import aiohttp

BASE_URL = "https://api.henrikdev.xyz"


def _riot_path(name: str, tag: str) -> str:
    """Riot IDs can contain spaces and other characters that aren't URL-safe."""
    return f"{quote(name, safe='')}/{quote(tag, safe='')}"


class HenrikClient:
    """Thin async wrapper around the HenrikDev Valorant API."""

    def __init__(self):
        self.api_key = os.getenv("HENRIK_API_KEY", "")

    def _headers(self):
        return {"Authorization": self.api_key} if self.api_key else {}

    async def _get(self, path: str, params: dict | None = None):
        url = f"{BASE_URL}{path}"
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=self._headers(), params=params) as resp:
                if "application/json" in resp.headers.get("Content-Type", ""):
                    data = await resp.json()
                else:
                    data = await resp.read()
                return resp.status, data

    async def get_account(self, name: str, tag: str):
        return await self._get(f"/valorant/v2/account/{_riot_path(name, tag)}")

    async def get_mmr(self, region: str, name: str, tag: str):
        return await self._get(f"/valorant/v2/mmr/{region}/{_riot_path(name, tag)}")

    async def get_match_history(
        self,
        region: str,
        name: str,
        tag: str,
        mode: str | None = None,
        size: int | None = None,
    ):
        params = {}
        if mode:
            params["mode"] = mode
        if size:
            params["size"] = size
        return await self._get(
            f"/valorant/v3/matches/{region}/{_riot_path(name, tag)}", params=params or None
        )

    async def get_mmr_history(self, region: str, name: str, tag: str, platform: str = "pc"):
        return await self._get(f"/valorant/v2/mmr-history/{region}/{platform}/{_riot_path(name, tag)}")

    async def get_crosshair(self, code: str):
        return await self._get(f"/valorant/v1/crosshair/generate", params={"id": code})