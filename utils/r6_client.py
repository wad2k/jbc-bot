import os
import time

import aiohttp

BASE_URL = "https://public-api.arenyze.com/r6/api"
CACHE_SECONDS = 300
STALE_CACHE_SECONDS = 60  # the API is already fetching a newer copy, so check back sooner
TIMEOUT = aiohttp.ClientTimeout(total=20)


def _is_stale(data: dict) -> bool:
    blocks = [data, *data.values()]
    return any(isinstance(b, dict) and (b.get("_cache") or {}).get("stale") for b in blocks)


class R6Client:
    """Thin async wrapper around the R6Data (Arenyze) Rainbow Six Siege API."""

    def __init__(self):
        self.api_key = os.getenv("R6_API_KEY", "")
        self._cache = {}

    async def _get(self, path: str, params: dict):
        """Successful responses are cached for a few minutes, as API keys are rate limited."""
        now = time.monotonic()
        self._cache = {k: v for k, v in self._cache.items() if v[0] > now}

        key = (path, tuple(sorted((k, v.lower()) for k, v in params.items())))
        if key in self._cache:
            return 200, self._cache[key][1]

        async with aiohttp.ClientSession(timeout=TIMEOUT) as session:
            async with session.get(
                f"{BASE_URL}{path}", headers={"api-key": self.api_key}, params=params
            ) as resp:
                if resp.status != 200:
                    return resp.status, None
                data = await resp.json()

        ttl = STALE_CACHE_SECONDS if _is_stale(data) else CACHE_SECONDS
        self._cache[key] = (now + ttl, data)
        return 200, data

    async def get_profile(self, name: str, platform: str):
        return await self._get("/v2/profile", {"nameOnPlatform": name, "platformType": platform})

    async def get_operators(self, name: str, platform: str, modes: str = "all"):
        return await self._get(
            "/v2/operators", {"nameOnPlatform": name, "platformType": platform, "modes": modes}
        )
