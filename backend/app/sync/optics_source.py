from __future__ import annotations

from typing import Any

import httpx

from app.config import Settings
from app.data.gis_reader import GisError


class OpticsSourceClient:
    """HTTP client for the optics-dump sidecar next to tochka-gis Postgres."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @property
    def enabled(self) -> bool:
        return bool(self._settings.optics_source_url.strip() and self._settings.optics_source_token)

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._settings.optics_source_token}",
            "Accept": "application/json",
        }

    def _url(self, path: str) -> str:
        return self._settings.optics_source_url.rstrip("/") + path

    async def version(self, map_id: str) -> dict[str, Any]:
        try:
            async with httpx.AsyncClient(
                timeout=self._settings.optics_source_timeout_seconds
            ) as client:
                response = await client.get(
                    self._url(f"/maps/{map_id}/optical/version"),
                    headers=self._headers(),
                )
        except httpx.HTTPError as exc:
            raise GisError(502, "OPTICS_SOURCE_UNAVAILABLE", "Optics dump unreachable") from exc
        return self._parse(response)

    async def dump(self, map_id: str) -> dict[str, Any]:
        try:
            async with httpx.AsyncClient(
                timeout=self._settings.optics_source_timeout_seconds
            ) as client:
                response = await client.get(
                    self._url(f"/maps/{map_id}/optical"),
                    headers=self._headers(),
                )
        except httpx.HTTPError as exc:
            raise GisError(502, "OPTICS_SOURCE_UNAVAILABLE", "Optics dump unreachable") from exc
        return self._parse(response)

    @staticmethod
    def _parse(response: httpx.Response) -> dict[str, Any]:
        if response.status_code == 404:
            raise GisError(404, "MAP_NOT_FOUND", "Optics map not found")
        if response.status_code == 401:
            raise GisError(401, "OPTICS_SOURCE_UNAUTHORIZED", "Optics dump rejected token")
        if response.status_code >= 400:
            raise GisError(
                502,
                "OPTICS_SOURCE_ERROR",
                f"Optics dump HTTP {response.status_code}",
            )
        data = response.json()
        if not isinstance(data, dict):
            raise GisError(502, "OPTICS_SOURCE_INVALID", "Optics dump returned non-object")
        return data
