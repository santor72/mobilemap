from __future__ import annotations

from typing import Any

import httpx

from app.config import Settings
from app.topology.match import join_noc_url


class NocError(Exception):
    """NOC topology request failed. The message must not include the token."""


class NocTopologyClient:
    """Fetches the global port graph once per sync process."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._done = False
        self._payload: dict[str, Any] | None = None
        self._error: Exception | None = None

    @property
    def enabled(self) -> bool:
        settings = self._settings
        return bool(
            settings.noc_url.strip()
            and settings.noc_private_token.strip()
            and settings.noc_topology_endpoint.strip()
        )

    async def fetch(self) -> dict[str, Any]:
        if self._done:
            if self._error is not None:
                raise self._error
            assert self._payload is not None
            return self._payload
        self._done = True
        try:
            self._payload = await self._load()
        except Exception as exc:
            self._error = exc
            raise
        return self._payload

    async def _load(self) -> dict[str, Any]:
        url = join_noc_url(self._settings.noc_url, self._settings.noc_topology_endpoint)
        headers = {
            "Private-Token": self._settings.noc_private_token,
            "Accept": "application/json",
        }
        try:
            async with httpx.AsyncClient(
                timeout=self._settings.noc_timeout_seconds,
                verify=self._settings.noc_tls_verify,
            ) as client:
                # Gufo/custom NBI topology is POST-only; GET returns HTML 404.
                response = await client.post(url, headers=headers, json={})
        except httpx.ConnectError as exc:
            cause = str(exc) or type(exc).__name__
            if "CERTIFICATE_VERIFY_FAILED" in cause or "certificate" in cause.lower():
                raise NocError(
                    "NOC TLS certificate verify failed; set NOC_TLS_VERIFY=false for self-signed"
                ) from exc
            raise NocError(f"NOC topology unreachable: {cause}") from exc
        except httpx.HTTPError as exc:
            raise NocError(f"NOC topology unreachable: {exc}") from exc
        if response.status_code in (401, 403):
            raise NocError("NOC topology rejected the token")
        if response.status_code >= 400:
            raise NocError(f"NOC topology HTTP {response.status_code}")
        try:
            data = response.json()
        except ValueError as exc:
            raise NocError("NOC topology returned invalid JSON") from exc
        if not isinstance(data, dict):
            raise NocError("NOC topology returned a non-object")
        return data
