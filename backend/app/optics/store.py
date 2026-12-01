from __future__ import annotations

from typing import Any

import asyncpg

from app.optics.network import OpticalGraph, build_graph, node_scheme, trace_fiber


async def has_optical_node(pool: asyncpg.Pool, feature_id: str) -> bool:
    return bool(
        await pool.fetchval(
            "SELECT 1 FROM optical_nodes WHERE feature_id = $1::uuid",
            feature_id,
        )
    )


async def load_graph_for_map(pool: asyncpg.Pool, map_id: str) -> OpticalGraph:
    nodes = await pool.fetch(
        """
        SELECT n.feature_id, n.width, n.height, n.version, COALESCE(f.title, '') AS title
        FROM optical_nodes n
        LEFT JOIN features f ON f.id = n.feature_id
        WHERE n.map_id = $1::uuid
        """,
        map_id,
    )
    cables = await pool.fetch("SELECT * FROM optical_cables WHERE map_id = $1::uuid", map_id)
    fibers = await pool.fetch("SELECT * FROM optical_fibers WHERE map_id = $1::uuid", map_id)
    crosses = await pool.fetch("SELECT * FROM optical_crosses WHERE map_id = $1::uuid", map_id)
    splitters = await pool.fetch("SELECT * FROM optical_splitters WHERE map_id = $1::uuid", map_id)
    devices = await pool.fetch("SELECT * FROM optical_devices WHERE map_id = $1::uuid", map_id)
    muxes = await pool.fetch("SELECT * FROM optical_muxes WHERE map_id = $1::uuid", map_id)
    links = await pool.fetch("SELECT * FROM optical_links WHERE map_id = $1::uuid", map_id)
    types = await pool.fetch("SELECT name, losses FROM optical_splitter_types")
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
    by_id = {r["id"]: r for r in points}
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
    by_cable = {r["id"]: r["geometry"] for r in routes}
    shapes: list[dict[str, Any]] = []
    for p in points:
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
