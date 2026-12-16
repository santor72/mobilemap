from __future__ import annotations

import json
import uuid
from typing import Any

import asyncpg

from app.topology.match import TopologyLink, assemble_network_features


def _empty(ready: bool) -> dict[str, Any]:
    collection = assemble_network_features([], {})
    collection["meta"]["ready"] = ready
    collection["meta"]["link_count"] = 0
    return collection


def _uuid(value: str) -> uuid.UUID | None:
    try:
        return uuid.UUID(str(value))
    except (TypeError, ValueError):
        return None


async def replace_network_links(
    conn: asyncpg.Connection,
    map_id: str,
    links: list[TopologyLink],
    stats: dict[str, Any],
) -> None:
    await conn.execute("DELETE FROM network_links WHERE map_id = $1::uuid", map_id)
    rows = []
    for link in links:
        source = _uuid(link.source_node)
        target = _uuid(link.target_node)
        if source is None or target is None:
            continue
        rows.append(
            (
                map_id,
                source,
                target,
                link.source_int,
                link.target_int,
                link.source_name,
                link.target_name,
            )
        )
    if rows:
        await conn.executemany(
            """
            INSERT INTO network_links(
                map_id, source_node, target_node, source_int, target_int,
                source_name, target_name
            )
            VALUES($1::uuid, $2, $3, $4, $5, $6, $7)
            """,
            rows,
        )
    stored = dict(stats)
    stored["links"] = len(rows)
    await conn.execute(
        """
        INSERT INTO network_sync_state(map_id, built_at, stats)
        VALUES($1::uuid, now(), $2::jsonb)
        ON CONFLICT (map_id) DO UPDATE
        SET built_at = now(), stats = EXCLUDED.stats
        """,
        map_id,
        json.dumps(stored),
    )


async def network_collection(pool: asyncpg.Pool, map_id: str) -> dict[str, Any]:
    """Links stored at the last topology sync. Coordinates come from features."""
    built = await pool.fetchval(
        "SELECT built_at FROM network_sync_state WHERE map_id = $1::uuid",
        map_id,
    )
    if built is None:
        return _empty(False)

    rows = await pool.fetch(
        """
        SELECT source_node::text AS source_node,
               target_node::text AS target_node,
               source_int,
               target_int,
               source_name,
               target_name
        FROM network_links
        WHERE map_id = $1::uuid
        """,
        map_id,
    )
    if not rows:
        return _empty(True)

    links = [
        TopologyLink(
            source_node=row["source_node"],
            target_node=row["target_node"],
            source_int=row["source_int"] or "",
            target_int=row["target_int"] or "",
            source_name=row["source_name"] or "",
            target_name=row["target_name"] or "",
        )
        for row in rows
    ]
    node_ids = list({link.source_node for link in links} | {link.target_node for link in links})
    points = await pool.fetch(
        """
        SELECT id::text AS id,
               COALESCE(title, '') AS title,
               ST_X(ST_Centroid(geom)) AS lon,
               ST_Y(ST_Centroid(geom)) AS lat
        FROM features
        WHERE id = ANY($1::uuid[]) AND geom IS NOT NULL
        """,
        node_ids,
    )
    coords: dict[str, tuple[float, float]] = {}
    titles: dict[str, str] = {}
    for row in points:
        if row["lon"] is None or row["lat"] is None:
            continue
        coords[row["id"]] = (float(row["lon"]), float(row["lat"]))
        titles[row["id"]] = row["title"] or ""
    return assemble_network_features(links, coords, titles)
