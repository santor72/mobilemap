from __future__ import annotations

import json
from typing import Any

import asyncpg

from app.optics.network import (
    Device,
    OpticalGraph,
    active_cable_projection,
    active_device_links,
    active_projection,
    assemble_active_features,
    build_graph,
    edges_from_projection,
    node_scheme,
    trace_fiber,
    without_v1,
)

V1_COLOR = "#1b8a3e"
V2_COLOR = "#7b2cbf"


def _as_geojson(value: Any) -> dict[str, Any] | None:
    """asyncpg returns PG json as str unless a codec is registered."""
    if value is None:
        return None
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            return None
    return value if isinstance(value, dict) else None


async def active_device_names(pool: asyncpg.Pool, node_id: str) -> list[str]:
    """Equipment drawn for this node, in pin order. Empty when the node is not on the layer."""
    rows = await pool.fetch(
        """
        SELECT COALESCE(
                   NULLIF(BTRIM(d.name), ''),
                   NULLIF(BTRIM(d.model), ''),
                   NULLIF(BTRIM(d.kind), ''),
                   'Устройство'
               ) AS label
        FROM optical_active_devices a
        JOIN optical_devices d ON d.id = a.device_id AND d.map_id = a.map_id
        WHERE a.node_id = $1::uuid
        ORDER BY label
        """,
        node_id,
    )
    return [" ".join(str(row["label"]).split()) for row in rows]


async def has_optical_node(pool: asyncpg.Pool, feature_id: str) -> bool:
    return bool(
        await pool.fetchval(
            "SELECT 1 FROM optical_nodes WHERE feature_id = $1::uuid",
            feature_id,
        )
    )


async def list_optical_devices(
    pool: asyncpg.Pool,
    *,
    map_id: str | None = None,
    require_ip: bool = False,
    require_coords: bool = False,
) -> list[dict[str, Any]]:
    """Devices for external ETL: host/ip + coordinates of the parent node feature."""
    params: list[Any] = []
    where = ["TRUE"]
    if map_id:
        params.append(map_id)
        where.append(f"d.map_id = ${len(params)}::uuid")
    if require_ip:
        where.append("NULLIF(BTRIM(COALESCE(d.ip, '')), '') IS NOT NULL")

    sql = f"""
        SELECT
            d.id::text AS id,
            d.map_id::text AS map_id,
            d.node::text AS node_id,
            d.kind,
            d.model,
            d.name,
            NULLIF(BTRIM(COALESCE(d.host, '')), '') AS host,
            NULLIF(BTRIM(COALESCE(d.ip, '')), '') AS ip,
            f.title AS node_title,
            CASE
                WHEN f.geom IS NOT NULL AND ST_GeometryType(f.geom) = 'ST_Point'
                THEN ST_X(f.geom)
                WHEN f.geom IS NOT NULL
                THEN ST_X(ST_Centroid(f.geom))
                ELSE NULL
            END AS lon,
            CASE
                WHEN f.geom IS NOT NULL AND ST_GeometryType(f.geom) = 'ST_Point'
                THEN ST_Y(f.geom)
                WHEN f.geom IS NOT NULL
                THEN ST_Y(ST_Centroid(f.geom))
                ELSE NULL
            END AS lat
        FROM optical_devices d
        LEFT JOIN features f ON f.id = d.node
        WHERE {" AND ".join(where)}
        ORDER BY d.map_id, d.ip NULLS LAST, d.host NULLS LAST, d.id
    """
    rows = await pool.fetch(sql, *params)
    out: list[dict[str, Any]] = []
    for r in rows:
        lon = float(r["lon"]) if r["lon"] is not None else None
        lat = float(r["lat"]) if r["lat"] is not None else None
        if require_coords and (lon is None or lat is None):
            continue
        out.append(
            {
                "id": r["id"],
                "map_id": r["map_id"],
                "node_id": r["node_id"],
                "node_title": r["node_title"],
                "kind": r["kind"],
                "model": r["model"] or "",
                "name": r["name"] or "",
                "host": r["host"],
                "ip": r["ip"],
                "lon": lon,
                "lat": lat,
            }
        )
    return out


async def load_graph_for_map(
    db: asyncpg.Pool | asyncpg.Connection, map_id: str
) -> OpticalGraph:
    nodes = await db.fetch(
        """
        SELECT n.feature_id, n.width, n.height, n.version, COALESCE(f.title, '') AS title
        FROM optical_nodes n
        LEFT JOIN features f ON f.id = n.feature_id
        WHERE n.map_id = $1::uuid
        """,
        map_id,
    )
    cables = await db.fetch("SELECT * FROM optical_cables WHERE map_id = $1::uuid", map_id)
    fibers = await db.fetch("SELECT * FROM optical_fibers WHERE map_id = $1::uuid", map_id)
    crosses = await db.fetch("SELECT * FROM optical_crosses WHERE map_id = $1::uuid", map_id)
    splitters = await db.fetch("SELECT * FROM optical_splitters WHERE map_id = $1::uuid", map_id)
    devices = await db.fetch("SELECT * FROM optical_devices WHERE map_id = $1::uuid", map_id)
    muxes = await db.fetch("SELECT * FROM optical_muxes WHERE map_id = $1::uuid", map_id)
    links = await db.fetch("SELECT * FROM optical_links WHERE map_id = $1::uuid", map_id)
    types = await db.fetch("SELECT name, losses FROM optical_splitter_types")
    return build_graph(
        {
            "nodes": [dict(r) for r in nodes],
            "cables": [dict(r) for r in cables],
            "fibers": [dict(r) for r in fibers],
            "crosses": [dict(r) for r in crosses],
            "splitters": [dict(r) for r in splitters],
            "devices": [dict(r) for r in devices],
            "muxes": [dict(r) for r in muxes],
            "links": [dict(r) for r in links],
            "types": [dict(r) for r in types],
        }
    )


async def map_id_for_node(pool: asyncpg.Pool, feature_id: str) -> str | None:
    return await pool.fetchval(
        "SELECT map_id::text FROM optical_nodes WHERE feature_id = $1::uuid",
        feature_id,
    )


async def map_id_for_fiber(pool: asyncpg.Pool, fiber_id: str) -> str | None:
    return await pool.fetchval(
        "SELECT map_id::text FROM optical_fibers WHERE id = $1::uuid",
        fiber_id,
    )


def _empty_active(ready: bool) -> dict[str, Any]:
    collection = assemble_active_features([], {}, {}, {}, {})
    collection["meta"]["ready"] = ready
    return collection


async def _insert_projection(
    conn: asyncpg.Connection,
    map_id: str,
    devices: list[dict[str, str]],
    cables: list[dict[str, str]],
    source: str,
) -> None:
    if devices:
        await conn.executemany(
            """
            INSERT INTO optical_active_devices(map_id, device_id, node_id, source)
            VALUES($1::uuid, $2::uuid, $3::uuid, $4)
            """,
            [(map_id, row["device_id"], row["node_id"], source) for row in devices],
        )
    if cables:
        await conn.executemany(
            """
            INSERT INTO optical_active_cables(map_id, cable_id, node_from, node_to, source)
            VALUES($1::uuid, $2::uuid, $3::uuid, $4::uuid, $5)
            """,
            [
                (
                    map_id,
                    row["cable_id"],
                    row["node_from"] or None,
                    row["node_to"] or None,
                    source,
                )
                for row in cables
            ],
        )


async def rebuild_active_projection(
    conn: asyncpg.Connection, map_id: str
) -> dict[str, int]:
    """Store V1 fiber paths and the V2 cable routes that V1 does not already cover."""
    graph = await load_graph_for_map(conn, map_id)
    v1_devices, v1_cables = active_projection(active_device_links(graph))
    v2_devices, v2_cables = without_v1(
        *active_cable_projection(graph), v1_devices, v1_cables
    )
    await conn.execute(
        "DELETE FROM optical_active_devices WHERE map_id = $1::uuid", map_id
    )
    await conn.execute(
        "DELETE FROM optical_active_cables WHERE map_id = $1::uuid", map_id
    )
    await _insert_projection(conn, map_id, v1_devices, v1_cables, "v1")
    await _insert_projection(conn, map_id, v2_devices, v2_cables, "v2")
    await conn.execute(
        """
        UPDATE optical_sync_state
        SET active_built_at = now(),
            stats = COALESCE(stats, '{}'::jsonb) || $2::jsonb
        WHERE map_id = $1::uuid
        """,
        map_id,
        json.dumps(
            {
                "active_devices": len(v1_devices),
                "active_cables": len(v1_cables),
                "active_v2_devices": len(v2_devices),
                "active_v2_cables": len(v2_cables),
            }
        ),
    )
    return {
        "devices": len(v1_devices),
        "cables": len(v1_cables),
        "v2_devices": len(v2_devices),
        "v2_cables": len(v2_cables),
    }


async def active_equipment_collection(pool: asyncpg.Pool, map_id: str) -> dict[str, Any]:
    """Devices and cables stored at the last optical sync. No graph walk."""
    built = await pool.fetchval(
        "SELECT active_built_at FROM optical_sync_state WHERE map_id = $1::uuid",
        map_id,
    )
    if built is None:
        return _empty_active(False)

    device_rows = await pool.fetch(
        """
        SELECT a.device_id::text AS device_id,
               a.node_id::text AS node_id,
               COALESCE(a.source, 'v1') AS source,
               COALESCE(d.kind, '') AS kind,
               COALESCE(d.model, '') AS model,
               COALESCE(d.name, '') AS name
        FROM optical_active_devices a
        JOIN optical_devices d ON d.id = a.device_id AND d.map_id = a.map_id
        WHERE a.map_id = $1::uuid
        """,
        map_id,
    )
    cable_rows = await pool.fetch(
        """
        SELECT cable_id::text AS cable_id,
               node_from::text AS node_from,
               node_to::text AS node_to,
               COALESCE(source, 'v1') AS source
        FROM optical_active_cables
        WHERE map_id = $1::uuid
        """,
        map_id,
    )
    grouped: dict[str, dict[str, list[dict[str, str]]]] = {
        "v1": {"devices": [], "cables": []},
        "v2": {"devices": [], "cables": []},
    }
    devices: dict[str, Device] = {}
    for row in device_rows:
        source = row["source"] if row["source"] in grouped else "v1"
        grouped[source]["devices"].append(
            {"device_id": row["device_id"], "node_id": row["node_id"]}
        )
        devices[row["device_id"]] = Device(
            id=row["device_id"],
            node=row["node_id"],
            kind=row["kind"],
            model=row["model"],
            name=row["name"],
            host=None,
            ip=None,
            x=0,
            y=0,
            rotation=0,
            flip=False,
            ports=[],
            status={},
            status_at=None,
        )
    for row in cable_rows:
        source = row["source"] if row["source"] in grouped else "v1"
        grouped[source]["cables"].append(
            {
                "cable_id": row["cable_id"],
                "node_from": row["node_from"] or "",
                "node_to": row["node_to"] or "",
            }
        )
    device_list = grouped["v1"]["devices"] + grouped["v2"]["devices"]
    cable_list = grouped["v1"]["cables"] + grouped["v2"]["cables"]
    if not device_list and not cable_list:
        empty = _empty_active(True)
        empty["meta"].update({"v1_points": 0, "v1_lines": 0, "v2_points": 0, "v2_lines": 0})
        return empty

    node_ids = {row["node_id"] for row in device_list}
    cable_ids = [row["cable_id"] for row in cable_list]
    for row in cable_list:
        if row["node_from"]:
            node_ids.add(row["node_from"])
        if row["node_to"]:
            node_ids.add(row["node_to"])

    points = await pool.fetch(
        """
        SELECT id::text AS id,
               COALESCE(title, '') AS title,
               ST_X(ST_Centroid(geom)) AS lon,
               ST_Y(ST_Centroid(geom)) AS lat
        FROM features
        WHERE id = ANY($1::uuid[]) AND geom IS NOT NULL
        """,
        list(node_ids),
    )
    node_xy: dict[str, tuple[float, float]] = {}
    node_title: dict[str, str] = {}
    for row in points:
        if row["lon"] is None or row["lat"] is None:
            continue
        node_xy[row["id"]] = (float(row["lon"]), float(row["lat"]))
        node_title[row["id"]] = row["title"] or ""

    cable_geometry: dict[str, dict[str, Any]] = {}
    if cable_ids:
        routes = await pool.fetch(
            """
            SELECT c.id::text AS id, ST_AsGeoJSON(f.geom)::json AS geometry
            FROM optical_cables c
            JOIN features f ON f.id = c.feature_id
            WHERE c.id = ANY($1::uuid[])
              AND f.geom IS NOT NULL
              AND ST_GeometryType(f.geom) IN ('ST_LineString', 'ST_MultiLineString')
            """,
            cable_ids,
        )
        for row in routes:
            geom = _as_geojson(row["geometry"])
            if geom:
                cable_geometry[row["id"]] = geom

    parts = []
    for source, color in (("v1", V1_COLOR), ("v2", V2_COLOR)):
        parts.append(
            assemble_active_features(
                edges_from_projection(grouped[source]["devices"], grouped[source]["cables"]),
                devices,
                node_xy,
                node_title,
                cable_geometry,
                color,
            )
        )
    v1_part, v2_part = parts
    return {
        "type": "FeatureCollection",
        "features": [*v1_part["features"], *v2_part["features"]],
        "truncated": False,
        "thinned": False,
        "meta": {
            "ready": True,
            "point_count": v1_part["meta"]["point_count"] + v2_part["meta"]["point_count"],
            "line_count": v1_part["meta"]["line_count"] + v2_part["meta"]["line_count"],
            "v1_points": v1_part["meta"]["point_count"],
            "v1_lines": v1_part["meta"]["line_count"],
            "v2_points": v2_part["meta"]["point_count"],
            "v2_lines": v2_part["meta"]["line_count"],
        },
    }


async def scheme_for_feature(pool: asyncpg.Pool, feature_id: str) -> dict[str, Any] | None:
    map_id = await map_id_for_node(pool, feature_id)
    if not map_id:
        return None
    graph = await load_graph_for_map(pool, map_id)
    scheme = node_scheme(graph, feature_id)
    if not scheme:
        return None
    description = await pool.fetchval(
        "SELECT COALESCE(description, '') FROM features WHERE id = $1::uuid",
        feature_id,
    )
    return {**scheme, "description": description or "", "canEdit": False}


async def trace_fiber_shapes(
    pool: asyncpg.Pool, fiber_id: str, side: int, lambda_nm: int | None = None
) -> dict[str, Any] | None:
    map_id = await map_id_for_fiber(pool, fiber_id)
    if not map_id:
        return None
    graph = await load_graph_for_map(pool, map_id)
    traced = trace_fiber(graph, fiber_id, side, lambda_nm)
    if not traced:
        return None
    node_ids = sorted(
        {
            nid
            for h in traced["hops"]
            for nid in (h["from"], h["to"])
            if nid
        }
    )
    points = await pool.fetch(
        """
        SELECT id::text AS id, title, ST_AsGeoJSON(geom)::json AS geometry
        FROM features
        WHERE id = ANY($1::uuid[]) AND ST_GeometryType(geom) = 'ST_Point'
        """,
        node_ids,
    )
    by_id: dict[str, dict[str, Any]] = {}
    for r in points:
        geom = _as_geojson(r["geometry"])
        if not geom:
            continue
        by_id[r["id"]] = {"id": r["id"], "title": r["title"], "geometry": geom}
    cable_ids = list({h["cableId"] for h in traced["hops"]})
    routes = await pool.fetch(
        """
        SELECT c.id::text AS id, ST_AsGeoJSON(f.geom)::json AS geometry
        FROM optical_cables c
        JOIN features f ON f.id = c.feature_id
        WHERE c.id = ANY($1::uuid[])
          AND ST_GeometryType(f.geom) IN ('ST_LineString', 'ST_MultiLineString')
        """,
        cable_ids,
    )
    by_cable = {
        r["id"]: geom
        for r in routes
        if (geom := _as_geojson(r["geometry"])) is not None
    }
    shapes: list[dict[str, Any]] = []
    for p in by_id.values():
        shapes.append(
            {
                "type": "Feature",
                "properties": {"id": p["id"], "kind": "Point", "title": p["title"]},
                "geometry": p["geometry"],
            }
        )
    seen_cables: set[str] = set()
    for h in traced["hops"]:
        cid = h["cableId"]
        if cid in seen_cables:
            continue
        seen_cables.add(cid)
        geom = by_cable.get(cid)
        schematic = False
        if not geom:
            a = by_id.get(h["from"])
            b = by_id.get(h["to"])
            if a and b:
                geom = {
                    "type": "LineString",
                    "coordinates": [
                        a["geometry"]["coordinates"],
                        b["geometry"]["coordinates"],
                    ],
                }
                schematic = True
        if geom:
            shapes.append(
                {
                    "type": "Feature",
                    "properties": {
                        "id": cid,
                        "kind": "LineString",
                        "schematic": schematic,
                    },
                    "geometry": geom,
                }
            )
    nodes = {
        "": {"id": "", "title": "Свободный конец"},
        **{
            nid: {
                "id": nid,
                "title": by_id[nid]["title"] if nid in by_id else graph.nodes.get(nid, {}).get("title", ""),
            }
            for nid in node_ids
        },
    }
    return {**traced, "nodes": nodes, "shapes": shapes}
