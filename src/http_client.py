from __future__ import annotations

import asyncio
import random
from typing import Any

import httpx

from .config import REQUEST_RETRIES, REQUEST_TIMEOUT_SECONDS, USER_AGENT


class HttpClient:
    def __init__(self) -> None:
        self._client = httpx.AsyncClient(
            follow_redirects=True,
            timeout=httpx.Timeout(REQUEST_TIMEOUT_SECONDS),
            limits=httpx.Limits(max_connections=12, max_keepalive_connections=12),
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
                "Accept-Language": "en-IN,en;q=0.9",
                "Cache-Control": "no-cache",
            },
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def get_text(self, url: str, headers: dict[str, str] | None = None) -> str:
        response = await self._request(url, headers)
        return response.text

    async def get_json(self, url: str, headers: dict[str, str] | None = None) -> Any:
        response = await self._request(url, headers)
        return response.json()

    async def _request(self, url: str, headers: dict[str, str] | None = None) -> httpx.Response:
        last_error: Exception | None = None
        for attempt in range(REQUEST_RETRIES + 1):
            try:
                await asyncio.sleep(random.uniform(0.15, 0.45))
                response = await self._client.get(url, headers=headers)
                if response.status_code in {429, 500, 502, 503, 504} and attempt < REQUEST_RETRIES:
                    retry_after = response.headers.get("Retry-After")
                    delay = float(retry_after) if retry_after and retry_after.isdigit() else 1.5 * (attempt + 1)
                    await asyncio.sleep(delay)
                    continue
                response.raise_for_status()
                return response
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_error = exc
                if attempt < REQUEST_RETRIES:
                    await asyncio.sleep(1.0 * (attempt + 1))
                    continue
                raise
        if last_error:
            raise last_error
        raise RuntimeError(f"Request failed without an exception: {url}")
