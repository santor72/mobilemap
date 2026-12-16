"""Match a NOC port graph onto optical devices by IP and build map features.

Unmatched NOC nodes are dropped, and so is every link that touches one.
An IP that sits on two different map nodes is ambiguous and is dropped too:
guessing a coordinate would draw the link in the wrong place.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping

LINK_COLOR = "#0b7dda"
_COORD_EPS = 1e-6


@dataclass(frozen=True)
class TopologyLink:
    source_node: str
    target_node: str
    source_int: str
    target_int: str
    source_name: str
    target_name: str


@dataclass
class _Place:
    node_id: str
    lon: float
    lat: float
    title: str


@dataclass
class TopologyMatch:
    links: list[TopologyLink] = field(default_factory=list)
    coords: dict[str, tuple[float, float]] = field(default_factory=dict)
    titles: dict[str, str] = field(default_factory=dict)
    stats: dict[str, int] = field(default_factory=dict)


def norm_ip(value: object) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    if not text:
        return ""
    if "/" in text:
        text = text.split("/", 1)[0].strip()
    return text.casefold()


def join_noc_url(base: str, endpoint: str) -> str:
    path = (endpoint or "").strip()
    if path and not path.startswith("/"):
        path = "/" + path
    return (base or "").rstrip("/") + path


def _clean(value: object) -> str:
    return " ".join(str(value or "").split())


def _nodes(payload: Mapping[str, Any]) -> list[dict[str, str]]:
    raw = payload.get("nodes")
    out: list[dict[str, str]] = []
    if isinstance(raw, dict):
        items = raw.items()
    elif isinstance(raw, list):
        items = ((None, node) for node in raw)
    else:
        return out
    for key, node in items:
        if not isinstance(node, dict):
            continue
        node_id = node.get("id")
        if node_id is None or node_id == "":
            node_id = key
        if node_id is None or node_id == "":
            continue
        out.append(
            {
                "id": str(node_id),
                "key": "" if key is None else str(key),
                "ip": norm_ip(node.get("ip")),
                "name": _clean(node.get("name")),
            }
        )
    return out


def _links(payload: Mapping[str, Any]) -> list[dict[str, str]]:
    raw = payload.get("links")
    if not isinstance(raw, list):
        return []
    out: list[dict[str, str]] = []
    for link in raw:
        if not isinstance(link, dict):
            continue
        source = link.get("source")
        target = link.get("target")
        if source is None or target is None or source == "" or target == "":
            continue
        out.append(
            {
                "source": str(source),
                "target": str(target),
                "source_int": _clean(link.get("source_int")),
                "target_int": _clean(link.get("target_int")),
            }
        )
    return out


def _places(equipment: Iterable[Mapping[str, Any]]) -> dict[str, dict[str, _Place]]:
    """IP → map node. A second node for the same IP makes the address ambiguous."""
    by_ip: dict[str, dict[str, _Place]] = {}
    for row in equipment:
        ip = norm_ip(row.get("ip"))
        node_id = str(row.get("node_id") or "").strip()
        lon = row.get("lon")
        lat = row.get("lat")
        if not ip or not node_id or lon is None or lat is None:
            continue
        try:
            lon_f = float(lon)
            lat_f = float(lat)
        except (TypeError, ValueError):
            continue
        bucket = by_ip.setdefault(ip, {})
        if node_id in bucket:
            continue
        bucket[node_id] = _Place(
            node_id=node_id,
            lon=lon_f,
            lat=lat_f,
            title=_clean(row.get("node_title")),
        )
    return by_ip


def _same_place(a: _Place, b: _Place) -> bool:
    return a.node_id == b.node_id or (
        abs(a.lon - b.lon) <= _COORD_EPS and abs(a.lat - b.lat) <= _COORD_EPS
    )


def match_topology(
    payload: Mapping[str, Any], equipment: Iterable[Mapping[str, Any]]
) -> TopologyMatch:
    places = _places(equipment)
    noc_nodes = _nodes(payload)
    noc_links = _links(payload)

    resolved: dict[str, _Place] = {}
    names: dict[str, str] = {}
    matched = unmatched = ambiguous = 0
    for node in noc_nodes:
        for alias in (node["id"], node["key"]):
            if alias and node["name"] and alias not in names:
                names[alias] = node["name"]
        if not node["ip"]:
            unmatched += 1
            continue
        found = places.get(node["ip"]) or {}
        if not found:
            unmatched += 1
            continue
        if len(found) > 1:
            ambiguous += 1
            continue
        place = next(iter(found.values()))
        matched += 1
        for alias in (node["id"], node["key"]):
            if alias:
                resolved[alias] = place

    seen: set[tuple[str, str, str, str]] = set()
    links: list[TopologyLink] = []
    dropped = 0
    coords: dict[str, tuple[float, float]] = {}
    titles: dict[str, str] = {}
    for link in noc_links:
        src = resolved.get(link["source"])
        dst = resolved.get(link["target"])
        if src is None or dst is None or _same_place(src, dst):
            dropped += 1
            continue
        key = (src.node_id, dst.node_id, link["source_int"], link["target_int"])
        if key in seen:
            dropped += 1
            continue
        seen.add(key)
        links.append(
            TopologyLink(
                source_node=src.node_id,
                target_node=dst.node_id,
                source_int=link["source_int"],
                target_int=link["target_int"],
                source_name=names.get(link["source"], ""),
                target_name=names.get(link["target"], ""),
            )
        )
        coords[src.node_id] = (src.lon, src.lat)
        coords[dst.node_id] = (dst.lon, dst.lat)
        titles.setdefault(src.node_id, src.title)
        titles.setdefault(dst.node_id, dst.title)

    links.sort(key=lambda item: (item.source_node, item.target_node, item.source_int, item.target_int))
    return TopologyMatch(
        links=links,
        coords=coords,
        titles=titles,
        stats={
            "noc_nodes": len(noc_nodes),
            "matched_nodes": matched,
            "unmatched_nodes": unmatched,
            "ambiguous_nodes": ambiguous,
            "noc_links": len(noc_links),
            "links": len(links),
            "dropped_links": dropped,
        },
    )


def _pair_label(link: TopologyLink) -> str:
    left = " ".join(part for part in (link.source_name, link.source_int) if part)
    right = " ".join(part for part in (link.target_name, link.target_int) if part)
    if left and right:
        return f"{left} → {right}"
    return left or right or "Связь"


def _point_title(node_id: str, titles: Mapping[str, str], links: list[TopologyLink]) -> str:
    title = _clean(titles.get(node_id))
    if title:
        return title
    for link in links:
        if link.source_node == node_id and link.source_name:
            return link.source_name
        if link.target_node == node_id and link.target_name:
            return link.target_name
    return "Узел"


def assemble_network_features(
    links: list[TopologyLink],
    coords: Mapping[str, tuple[float, float]],
    titles: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """One straight line per pair of nodes. Parallel ports share that line."""
    titles = titles or {}
    drawable: list[TopologyLink] = []
    for link in links:
        if link.source_node not in coords or link.target_node not in coords:
            continue
        if link.source_node == link.target_node:
            continue
        ax, ay = coords[link.source_node]
        bx, by = coords[link.target_node]
        if abs(ax - bx) <= _COORD_EPS and abs(ay - by) <= _COORD_EPS:
            continue
        drawable.append(link)

    grouped: dict[tuple[str, str], list[TopologyLink]] = defaultdict(list)
    for link in drawable:
        a, b = link.source_node, link.target_node
        grouped[(a, b) if a < b else (b, a)].append(link)

    point_style = {"markerShape": "circle", "iconColor": LINK_COLOR, "iconScale": 1.1}
    line_style = {"lineColor": LINK_COLOR, "lineWidth": 2.5, "lineOpacity": 0.95}
    features: list[dict[str, Any]] = []
    used: list[str] = []
    seen_nodes: set[str] = set()
    for node_id in sorted({node for pair in grouped for node in pair}):
        if node_id in seen_nodes or node_id not in coords:
            continue
        seen_nodes.add(node_id)
        used.append(node_id)
        lon, lat = coords[node_id]
        features.append(
            {
                "type": "Feature",
                "id": f"net:{node_id}",
                "geometry": {"type": "Point", "coordinates": [lon, lat]},
                "properties": {
                    "id": node_id,
                    "layer_id": "",
                    "kind": "Point",
                    "title": _point_title(node_id, titles, drawable),
                    "clickId": node_id,
                    "showLabel": True,
                    "overlay": "network",
                    "style": point_style,
                },
            }
        )

    for pair in sorted(grouped):
        group = grouped[pair]
        labels = [_pair_label(link) for link in group]
        shown = labels[:12]
        extra = len(labels) - len(shown)
        if extra:
            shown.append(f"+{extra}")
        hint = "\n".join(shown)
        ax, ay = coords[pair[0]]
        bx, by = coords[pair[1]]
        features.append(
            {
                "type": "Feature",
                "id": f"link:{pair[0]}:{pair[1]}",
                "geometry": {"type": "LineString", "coordinates": [[ax, ay], [bx, by]]},
                "properties": {
                    "id": f"link:{pair[0]}:{pair[1]}",
                    "layer_id": "",
                    "kind": "LineString",
                    "title": hint,
                    "hint": hint,
                    "overlay": "network",
                    "style": line_style,
                },
            }
        )

    points = len(used)
    return {
        "type": "FeatureCollection",
        "features": features,
        "truncated": False,
        "thinned": False,
        "meta": {
            "ready": True,
            "point_count": points,
            "line_count": len(grouped),
            "link_count": len(drawable),
        },
    }
