from __future__ import annotations

import json
from datetime import datetime
from typing import Any
from uuid import UUID

import asyncpg


def _uuid(value: Any) -> UUID | None:
    if value is None or value == "":
        return None
    return UUID(str(value))


def _dt(value: Any) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value
    text = str(value).replace("Z", "+00:00")
    return datetime.fromisoformat(text)


def _json(value: Any, default: Any) -> str:
    if value is None:
        return json.dumps(default)
    if isinstance(value, str):
        return value
    return json.dumps(value)


async def apply_optical_dump(
    conn: asyncpg.Connection, map_id: str, dump: dict[str, Any]
) -> dict[str, Any]:
    """Full replace of optical tables for one map inside an open transaction."""
    await conn.execute("DELETE FROM optical_fibers WHERE map_id = $1::uuid", map_id)
    await conn.execute("DELETE FROM optical_links WHERE map_id = $1::uuid", map_id)
    await conn.execute("DELETE FROM optical_crosses WHERE map_id = $1::uuid", map_id)
    await conn.execute("DELETE FROM optical_splitters WHERE map_id = $1::uuid", map_id)
    await conn.execute("DELETE FROM optical_devices WHERE map_id = $1::uuid", map_id)
    await conn.execute("DELETE FROM optical_muxes WHERE map_id = $1::uuid", map_id)
    await conn.execute("DELETE FROM optical_cables WHERE map_id = $1::uuid", map_id)
    await conn.execute("DELETE FROM optical_nodes WHERE map_id = $1::uuid", map_id)

    nodes = dump.get("nodes") or []
    for n in nodes:
        await conn.execute(
            """
            INSERT INTO optical_nodes(
                feature_id, map_id, width, height, source, source_id, version, updated_at
            ) VALUES(
                $1::uuid, $2::uuid, $3, $4, $5, $6, $7, COALESCE($8::timestamptz, now())
            )
            """,
            str(n["feature_id"]),
            map_id,
            int(n.get("width") or 1000),
            int(n.get("height") or 1000),
            n.get("source"),
            n.get("source_id"),
            int(n.get("version") or 1),
            _dt(n.get("updated_at")),
        )

    cables = dump.get("cables") or []
    for c in cables:
        await conn.execute(
            """
            INSERT INTO optical_cables(
                id, map_id, feature_id, node_a, node_b,
                edge_a, order_a, offset_a, edge_b, order_b, offset_b,
                fiber_count, name, source, source_id, version, updated_at
            ) VALUES(
                $1::uuid, $2::uuid, $3::uuid, $4::uuid, $5::uuid,
                $6, $7, $8, $9, $10, $11,
                $12, $13, $14, $15, $16, COALESCE($17::timestamptz, now())
            )
            """,
            str(c["id"]),
            map_id,
            _uuid(c.get("feature_id")),
            _uuid(c.get("node_a")),
            _uuid(c.get("node_b")),
            int(c.get("edge_a") or 1),
            c.get("order_a"),
            c.get("offset_a"),
            int(c.get("edge_b") or 3),
            c.get("order_b"),
            c.get("offset_b"),
            int(c["fiber_count"]),
            c.get("name") or "",
            c.get("source"),
            c.get("source_id"),
            int(c.get("version") or 1),
            _dt(c.get("updated_at")),
        )

    fibers = dump.get("fibers") or []
    for f in fibers:
        await conn.execute(
            """
            INSERT INTO optical_fibers(
                id, map_id, cable_id, number, module_color, color,
                position_a, position_b, label_a, label_b, source_id
            ) VALUES(
                $1::uuid, $2::uuid, $3::uuid, $4, $5, $6, $7, $8, $9, $10, $11
            )
            """,
            str(f["id"]),
            map_id,
            str(f["cable_id"]),
            int(f["number"]),
            int(f["module_color"]),
            int(f["color"]),
            int(f["position_a"]),
            int(f["position_b"]),
            f.get("label_a") or "",
            f.get("label_b") or "",
            f.get("source_id"),
        )

    links = dump.get("links") or []
    for link in links:
        await conn.execute(
            """
            INSERT INTO optical_links(
                id, map_id, node, a_kind, a_ref, a_side, a_port, a_source_kind,
                b_kind, b_ref, b_side, b_port, b_source_kind, source_id, created_at
            ) VALUES(
                $1::uuid, $2::uuid, $3::uuid, $4, $5::uuid, $6, $7, $8,
                $9, $10::uuid, $11, $12, $13, $14, COALESCE($15::timestamptz, now())
            )
            """,
            str(link["id"]),
            map_id,
            str(link["node"]),
            link["a_kind"],
            _uuid(link.get("a_ref")),
            int(link["a_side"]),
            int(link.get("a_port") or 0),
            link.get("a_source_kind"),
            link["b_kind"],
            _uuid(link.get("b_ref")),
            int(link["b_side"]),
            int(link.get("b_port") or 0),
            link.get("b_source_kind"),
            link.get("source_id"),
            _dt(link.get("created_at")),
        )

    for x in dump.get("crosses") or []:
        await conn.execute(
            """
            INSERT INTO optical_crosses(
                id, map_id, node, ports, edge, x, y, label, connectors, cable_side,
                port_labels, source, source_id
            ) VALUES(
                $1::uuid, $2::uuid, $3::uuid, $4, $5, $6, $7, $8, $9::jsonb, $10,
                $11::jsonb, $12, $13
            )
            """,
            str(x["id"]),
            map_id,
            str(x["node"]),
            int(x["ports"]),
            int(x.get("edge") or 0),
            int(x.get("x") or 0),
            int(x.get("y") or 0),
            x.get("label") or "",
            _json(x.get("connectors"), {}),
            int(x.get("cable_side") or 1),
            _json(x.get("port_labels"), {}),
            x.get("source"),
            x.get("source_id"),
        )

    for s in dump.get("splitters") or []:
        await conn.execute(
            """
            INSERT INTO optical_splitters(
                id, map_id, node, inputs, outputs, type, x, y, rotation, label,
                connectors, port_labels, source, source_id
            ) VALUES(
                $1::uuid, $2::uuid, $3::uuid, $4, $5, $6, $7, $8, $9, $10,
                $11::jsonb, $12::jsonb, $13, $14
            )
            """,
            str(s["id"]),
            map_id,
            str(s["node"]),
            int(s.get("inputs") or 1),
            int(s["outputs"]),
            s.get("type"),
            int(s.get("x") or 0),
            int(s.get("y") or 0),
            int(s.get("rotation") or 0),
            s.get("label") or "",
            _json(s.get("connectors"), {}),
            _json(s.get("port_labels"), {}),
            s.get("source"),
            s.get("source_id"),
        )

    for d in dump.get("devices") or []:
        await conn.execute(
            """
            INSERT INTO optical_devices(
                id, map_id, node, kind, model, name, host, ip, x, y, rotation, flip,
                ports, status, status_at
            ) VALUES(
                $1::uuid, $2::uuid, $3::uuid, $4, $5, $6, $7, $8, $9, $10, $11, $12,
                $13::jsonb, $14::jsonb, $15::timestamptz
            )
            """,
            str(d["id"]),
            map_id,
            str(d["node"]),
            d.get("kind") or "",
            d.get("model") or "",
            d.get("name") or "",
            d.get("host"),
            d.get("ip"),
            int(d.get("x") or 0),
            int(d.get("y") or 0),
            int(d.get("rotation") or 0),
            bool(d.get("flip") or False),
            _json(d.get("ports"), []),
            _json(d.get("status"), {}),
            _dt(d.get("status_at")),
        )

    for m in dump.get("muxes") or []:
        await conn.execute(
            """
            INSERT INTO optical_muxes(
                id, map_id, node, wavelengths, x, y, label, port_labels, created_at
            ) VALUES(
                $1::uuid, $2::uuid, $3::uuid, $4::jsonb, $5, $6, $7, $8::jsonb,
                COALESCE($9::timestamptz, now())
            )
            """,
            str(m["id"]),
            map_id,
            str(m["node"]),
            _json(m.get("wavelengths"), []),
            int(m.get("x") or 0),
            int(m.get("y") or 0),
            m.get("label") or "",
            _json(m.get("port_labels"), {}),
            _dt(m.get("created_at")),
        )

    # Splitter types are global catalogue rows; replace all from latest dump.
    await conn.execute("DELETE FROM optical_splitter_types")
    for t in dump.get("splitter_types") or []:
        await conn.execute(
            """
            INSERT INTO optical_splitter_types(name, outputs, losses, updated_at)
            VALUES($1, $2, $3::jsonb, COALESCE($4::timestamptz, now()))
            """,
            t["name"],
            int(t["outputs"]),
            _json(t.get("losses"), []),
            _dt(t.get("updated_at")),
        )

    version = dump.get("version") or {}
    fingerprint = str(version.get("fingerprint") or "")
    stats = {
        "nodes": len(nodes),
        "cables": len(cables),
        "fibers": len(fibers),
        "links": len(links),
        "crosses": len(dump.get("crosses") or []),
        "splitters": len(dump.get("splitters") or []),
        "devices": len(dump.get("devices") or []),
        "muxes": len(dump.get("muxes") or []),
        "splitter_types": len(dump.get("splitter_types") or []),
        "fingerprint": fingerprint,
    }
    await conn.execute(
        """
        INSERT INTO optical_sync_state(map_id, fingerprint, synced_at, stats)
        VALUES($1::uuid, $2, now(), $3::jsonb)
        ON CONFLICT (map_id) DO UPDATE
        SET fingerprint = EXCLUDED.fingerprint,
            synced_at = now(),
            stats = EXCLUDED.stats
        """,
        map_id,
        fingerprint,
        json.dumps(stats),
    )
    return stats
