"""Fixed SQL dumps of optical tables for one GIS map (imports.id)."""

from __future__ import annotations

import json
from typing import Any
from uuid import UUID

import asyncpg


def _jsonable(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, UUID):
        return str(value)
    if hasattr(value, "isoformat"):
        return value.isoformat()
    if isinstance(value, memoryview):
        return bytes(value).decode("utf-8", errors="replace")
    if isinstance(value, (dict, list)):
        return value
    return value


def _rows(records: list[asyncpg.Record]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for row in records:
        item = {k: _jsonable(row[k]) for k in row.keys()}
        out.append(item)
    return out


async def map_exists(conn: asyncpg.Connection, map_id: str) -> bool:
    return bool(
        await conn.fetchval("SELECT 1 FROM imports WHERE id = $1::uuid", map_id)
    )


async def dump_version(conn: asyncpg.Connection, map_id: str) -> dict[str, Any]:
    row = await conn.fetchrow(
        """
        WITH nodes AS (
          SELECT n.feature_id, n.updated_at
          FROM optical_nodes n
          JOIN features f ON f.id = n.feature_id
          JOIN layers l ON l.id = f.layer_id
          WHERE l.import_id = $1::uuid AND NOT f.deleted AND NOT l.deleted
        ),
        cables AS (
          SELECT c.id, c.updated_at
          FROM optical_cables c
          WHERE
            EXISTS (
              SELECT 1 FROM features f JOIN layers l ON l.id = f.layer_id
              WHERE f.id = c.feature_id AND l.import_id = $1::uuid
                AND NOT f.deleted AND NOT l.deleted
            )
            OR EXISTS (
              SELECT 1 FROM features f JOIN layers l ON l.id = f.layer_id
              WHERE f.id = c.node_a AND l.import_id = $1::uuid
                AND NOT f.deleted AND NOT l.deleted
            )
            OR EXISTS (
              SELECT 1 FROM features f JOIN layers l ON l.id = f.layer_id
              WHERE f.id = c.node_b AND l.import_id = $1::uuid
                AND NOT f.deleted AND NOT l.deleted
            )
        )
        SELECT
          (SELECT count(*)::bigint FROM nodes) AS nodes,
          (SELECT count(*)::bigint FROM cables) AS cables,
          (SELECT count(*)::bigint FROM optical_fibers f
             WHERE f.cable_id IN (SELECT id FROM cables)) AS fibers,
          (SELECT count(*)::bigint FROM optical_links k
             WHERE k.node IN (SELECT feature_id FROM nodes)) AS links,
          GREATEST(
            (SELECT max(updated_at) FROM nodes),
            (SELECT max(updated_at) FROM cables)
          ) AS max_updated_at
        """,
        map_id,
    )
    return {
        "map_id": map_id,
        "nodes": int(row["nodes"] or 0),
        "cables": int(row["cables"] or 0),
        "fibers": int(row["fibers"] or 0),
        "links": int(row["links"] or 0),
        "max_updated_at": _jsonable(row["max_updated_at"]),
        "fingerprint": (
            f"{row['nodes']}:{row['cables']}:{row['fibers']}:{row['links']}:"
            f"{_jsonable(row['max_updated_at']) or ''}"
        ),
    }


async def dump_map(conn: asyncpg.Connection, map_id: str) -> dict[str, Any]:
    version = await dump_version(conn, map_id)

    nodes = await conn.fetch(
        """
        SELECT n.feature_id, n.width, n.height, n.source, n.source_id, n.version, n.updated_at
        FROM optical_nodes n
        JOIN features f ON f.id = n.feature_id
        JOIN layers l ON l.id = f.layer_id
        WHERE l.import_id = $1::uuid AND NOT f.deleted AND NOT l.deleted
        """,
        map_id,
    )
    node_ids = [r["feature_id"] for r in nodes]

    cables = await conn.fetch(
        """
        SELECT c.id, c.feature_id, c.node_a, c.node_b,
               c.edge_a, c.order_a, c.offset_a, c.edge_b, c.order_b, c.offset_b,
               c.fiber_count, c.name, c.source, c.source_id, c.version, c.updated_at
        FROM optical_cables c
        WHERE
          EXISTS (
            SELECT 1 FROM features f JOIN layers l ON l.id = f.layer_id
            WHERE f.id = c.feature_id AND l.import_id = $1::uuid
              AND NOT f.deleted AND NOT l.deleted
          )
          OR EXISTS (
            SELECT 1 FROM features f JOIN layers l ON l.id = f.layer_id
            WHERE f.id = c.node_a AND l.import_id = $1::uuid
              AND NOT f.deleted AND NOT l.deleted
          )
          OR EXISTS (
            SELECT 1 FROM features f JOIN layers l ON l.id = f.layer_id
            WHERE f.id = c.node_b AND l.import_id = $1::uuid
              AND NOT f.deleted AND NOT l.deleted
          )
        """,
        map_id,
    )
    cable_ids = [r["id"] for r in cables]

    fibers = (
        await conn.fetch(
            """
            SELECT id, cable_id, number, module_color, color,
                   position_a, position_b, label_a, label_b, source_id
            FROM optical_fibers
            WHERE cable_id = ANY($1::uuid[])
            ORDER BY cable_id, number
            """,
            cable_ids,
        )
        if cable_ids
        else []
    )

    links = (
        await conn.fetch(
            """
            SELECT id, node, a_kind, a_ref, a_side, a_port, a_source_kind,
                   b_kind, b_ref, b_side, b_port, b_source_kind, source_id, created_at
            FROM optical_links
            WHERE node = ANY($1::uuid[])
            """,
            node_ids,
        )
        if node_ids
        else []
    )

    crosses = (
        await conn.fetch(
            """
            SELECT id, node, ports, edge, x, y, label, connectors, cable_side, port_labels,
                   source, source_id
            FROM optical_crosses
            WHERE node = ANY($1::uuid[])
            """,
            node_ids,
        )
        if node_ids
        else []
    )
    splitters = (
        await conn.fetch(
            """
            SELECT id, node, inputs, outputs, type, x, y, rotation, label,
                   connectors, port_labels, source, source_id
            FROM optical_splitters
            WHERE node = ANY($1::uuid[])
            """,
            node_ids,
        )
        if node_ids
        else []
    )
    devices = (
        await conn.fetch(
            """
            SELECT id, node, kind, model, name, host, ip, x, y, rotation, flip,
                   ports, status, status_at
            FROM optical_devices
            WHERE node = ANY($1::uuid[])
            """,
            node_ids,
        )
        if node_ids
        else []
    )
    muxes = (
        await conn.fetch(
            """
            SELECT id, node, wavelengths, x, y, label, port_labels, created_at
            FROM optical_muxes
            WHERE node = ANY($1::uuid[])
            """,
            node_ids,
        )
        if node_ids
        else []
    )
    types = await conn.fetch(
        "SELECT name, outputs, losses, updated_at FROM optical_splitter_types"
    )

    payload = {
        "map_id": map_id,
        "version": version,
        "nodes": _rows(nodes),
        "cables": _rows(cables),
        "fibers": _rows(fibers),
        "links": _rows(links),
        "crosses": _rows(crosses),
        "splitters": _rows(splitters),
        "devices": _rows(devices),
        "muxes": _rows(muxes),
        "splitter_types": _rows(types),
    }
    # Ensure jsonb fields stay JSON (asyncpg may already decode)
    for table in ("crosses", "splitters", "devices", "muxes", "splitter_types"):
        for row in payload[table]:
            for key, value in list(row.items()):
                if isinstance(value, str) and key in {
                    "connectors",
                    "port_labels",
                    "ports",
                    "status",
                    "wavelengths",
                    "losses",
                }:
                    try:
                        row[key] = json.loads(value)
                    except json.JSONDecodeError:
                        pass
    return payload
