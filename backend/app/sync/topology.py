from __future__ import annotations

import uuid
from typing import Any

import asyncpg

from app.config import Settings
from app.optics.store import list_optical_devices
from app.sync.noc_client import NocTopologyClient
from app.topology.match import match_topology
from app.topology.store import replace_network_links


def _uuid_ok(value: str) -> bool:
    try:
        uuid.UUID(str(value))
    except (TypeError, ValueError):
        return False
    return True


class TopologySyncPipeline:
    """Pull the NOC graph and store links whose both ends match this map."""

    def __init__(self, settings: Settings, client: NocTopologyClient | None = None) -> None:
        self._settings = settings
        self._client = client or NocTopologyClient(settings)

    async def sync_map(self, pool: asyncpg.Pool, map_id: str) -> dict[str, Any]:
        if not self._client.enabled:
            return {"skipped": True, "reason": "NOC_URL unset"}
        payload = await self._client.fetch()
        devices = await list_optical_devices(
            pool, map_id=map_id, require_ip=True, require_coords=True
        )
        matched = match_topology(payload, devices)
        stored = [
            link
            for link in matched.links
            if _uuid_ok(link.source_node) and _uuid_ok(link.target_node)
        ]
        stats = dict(matched.stats)
        stats["dropped_links"] += len(matched.links) - len(stored)
        stats["links"] = len(stored)
        async with pool.acquire() as conn:
            async with conn.transaction():
                await replace_network_links(conn, map_id, stored, stats)
        return stats
