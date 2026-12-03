from __future__ import annotations

import json
from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Any


@dataclass
class EndRef:
    kind: str
    ref: str | None
    side: int
    port: int
    source_kind: int | None = None


@dataclass
class Cable:
    id: str
    feature_id: str | None
    node_a: str | None
    node_b: str | None
    edge_a: int
    order_a: int | None
    offset_a: int | None
    edge_b: int
    order_b: int | None
    offset_b: int | None
    fiber_count: int
    name: str
    source_id: int | None


@dataclass
class Fiber:
    id: str
    cable_id: str
    number: int
    module: int
    color: int
    position_a: int
    position_b: int
    label_a: str
    label_b: str


@dataclass
class Cross:
    id: str
    node: str
    ports: int
    edge: int
    x: int
    y: int
    label: str
    connectors: dict[str, int]
    cable_side: int
    port_labels: dict[str, str]


@dataclass
class Splitter:
    id: str
    node: str
    inputs: int
    outputs: int
    type: str | None
    x: int
    y: int
    rotation: int
    label: str
    connectors: dict[str, int]
    port_labels: dict[str, str]


@dataclass
class Mux:
    id: str
    node: str
    wavelengths: list[int]
    x: int
    y: int
    label: str
    port_labels: dict[str, str]


@dataclass
class Device:
    id: str
    node: str
    kind: str
    model: str
    name: str
    host: str | None
    ip: str | None
    x: int
    y: int
    rotation: int
    flip: bool
    ports: list[dict[str, Any]]
    status: dict[str, Any]
    status_at: str | None


@dataclass
class Link:
    id: str
    node: str
    a: EndRef
    b: EndRef
    source_id: int | None
    created_at: str


@dataclass
class Connection:
    link: Link
    other: EndRef


@dataclass
class OpticalGraph:
    nodes: dict[str, dict[str, Any]] = field(default_factory=dict)
    cables: dict[str, Cable] = field(default_factory=dict)
    fibers: dict[str, Fiber] = field(default_factory=dict)
    crosses: dict[str, Cross] = field(default_factory=dict)
    splitters: dict[str, Splitter] = field(default_factory=dict)
    devices: dict[str, Device] = field(default_factory=dict)
    muxes: dict[str, Mux] = field(default_factory=dict)
    types: dict[str, list[float | None]] = field(default_factory=dict)
    fibers_of: dict[str, list[Fiber]] = field(default_factory=lambda: defaultdict(list))
    cables_at: dict[str, list[Cable]] = field(default_factory=lambda: defaultdict(list))
    links_at: dict[str, list[Link]] = field(default_factory=lambda: defaultdict(list))
    link_on_end: dict[str, Connection] = field(default_factory=dict)
    links_on_end: dict[str, list[Connection]] = field(
        default_factory=lambda: defaultdict(list)
    )


def _port_key(kind: str, ref: str | None, side: int, port: int) -> str:
    return f"{kind}:{ref}:{side}:{port}"


def _json_value(value: Any, default: Any) -> Any:
    """Normalize JSONB from asyncpg (often a str) or already-decoded Python values."""
    if value is None:
        return default
    if isinstance(value, (bytes, bytearray, memoryview)):
        value = bytes(value).decode("utf-8")
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return default
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return default
    return value


def build_graph(rows: dict[str, list[Any]]) -> OpticalGraph:
    g = OpticalGraph()
    for n in rows.get("nodes") or []:
        g.nodes[str(n["feature_id"])] = {
            "id": str(n["feature_id"]),
            "title": n.get("title") or "",
            "width": int(n.get("width") or 1000),
            "height": int(n.get("height") or 1000),
            "version": int(n.get("version") or 1),
        }
    for c in rows.get("cables") or []:
        cable = Cable(
            id=str(c["id"]),
            feature_id=str(c["feature_id"]) if c.get("feature_id") else None,
            node_a=str(c["node_a"]) if c.get("node_a") else None,
            node_b=str(c["node_b"]) if c.get("node_b") else None,
            edge_a=int(c.get("edge_a") or 1),
            order_a=c.get("order_a"),
            offset_a=c.get("offset_a"),
            edge_b=int(c.get("edge_b") or 3),
            order_b=c.get("order_b"),
            offset_b=c.get("offset_b"),
            fiber_count=int(c["fiber_count"]),
            name=c.get("name") or "",
            source_id=c.get("source_id"),
        )
        g.cables[cable.id] = cable
        if cable.node_a:
            g.cables_at[cable.node_a].append(cable)
        if cable.node_b and cable.node_b != cable.node_a:
            g.cables_at[cable.node_b].append(cable)
    for f in rows.get("fibers") or []:
        fiber = Fiber(
            id=str(f["id"]),
            cable_id=str(f["cable_id"]),
            number=int(f["number"]),
            module=int(f["module_color"]),
            color=int(f["color"]),
            position_a=int(f["position_a"]),
            position_b=int(f["position_b"]),
            label_a=f.get("label_a") or "",
            label_b=f.get("label_b") or "",
        )
        g.fibers[fiber.id] = fiber
        g.fibers_of[fiber.cable_id].append(fiber)
    for lst in g.fibers_of.values():
        lst.sort(key=lambda x: x.number)
    for x in rows.get("crosses") or []:
        g.crosses[str(x["id"])] = Cross(
            id=str(x["id"]),
            node=str(x["node"]),
            ports=int(x["ports"]),
            edge=int(x.get("edge") or 0),
            x=int(x.get("x") or 0),
            y=int(x.get("y") or 0),
            label=x.get("label") or "",
            connectors={
                str(k): int(v)
                for k, v in (_json_value(x.get("connectors"), {}) or {}).items()
            },
            cable_side=int(x.get("cable_side") or 1),
            port_labels={
                str(k): str(v)
                for k, v in (_json_value(x.get("port_labels"), {}) or {}).items()
            },
        )
    for s in rows.get("splitters") or []:
        g.splitters[str(s["id"])] = Splitter(
            id=str(s["id"]),
            node=str(s["node"]),
            inputs=int(s.get("inputs") or 1),
            outputs=int(s["outputs"]),
            type=s.get("type"),
            x=int(s.get("x") or 0),
            y=int(s.get("y") or 0),
            rotation=int(s.get("rotation") or 0),
            label=s.get("label") or "",
            connectors={
                str(k): int(v)
                for k, v in (_json_value(s.get("connectors"), {}) or {}).items()
            },
            port_labels={
                str(k): str(v)
                for k, v in (_json_value(s.get("port_labels"), {}) or {}).items()
            },
        )
    for t in rows.get("types") or []:
        losses = _json_value(t.get("losses"), []) or []
        g.types[str(t["name"])] = list(losses)
    for d in rows.get("devices") or []:
        status_at = d.get("status_at")
        ports = _json_value(d.get("ports"), []) or []
        status = _json_value(d.get("status"), {}) or {}
        g.devices[str(d["id"])] = Device(
            id=str(d["id"]),
            node=str(d["node"]),
            kind=d.get("kind") or "",
            model=d.get("model") or "",
            name=d.get("name") or "",
            host=d.get("host"),
            ip=d.get("ip"),
            x=int(d.get("x") or 0),
            y=int(d.get("y") or 0),
            rotation=int(d.get("rotation") or 0),
            flip=bool(d.get("flip") or False),
            ports=list(ports) if isinstance(ports, list) else [],
            status=dict(status) if isinstance(status, dict) else {},
            status_at=status_at.isoformat() if hasattr(status_at, "isoformat") else (str(status_at) if status_at else None),
        )
    for m in rows.get("muxes") or []:
        wavelengths = _json_value(m.get("wavelengths"), []) or []
        g.muxes[str(m["id"])] = Mux(
            id=str(m["id"]),
            node=str(m["node"]),
            wavelengths=[int(v) for v in wavelengths],
            x=int(m.get("x") or 0),
            y=int(m.get("y") or 0),
            label=m.get("label") or "",
            port_labels={
                str(k): str(v)
                for k, v in (_json_value(m.get("port_labels"), {}) or {}).items()
            },
        )
    for l in rows.get("links") or []:
        a = EndRef(
            kind=l["a_kind"],
            ref=str(l["a_ref"]) if l.get("a_ref") else None,
            side=int(l["a_side"]),
            port=int(l.get("a_port") or 0),
            source_kind=l.get("a_source_kind"),
        )
        b = EndRef(
            kind=l["b_kind"],
            ref=str(l["b_ref"]) if l.get("b_ref") else None,
            side=int(l["b_side"]),
            port=int(l.get("b_port") or 0),
            source_kind=l.get("b_source_kind"),
        )
        created = l.get("created_at")
        link = Link(
            id=str(l["id"]),
            node=str(l["node"]),
            a=a,
            b=b,
            source_id=l.get("source_id"),
            created_at=created.isoformat() if hasattr(created, "isoformat") else str(created or ""),
        )
        g.links_at[link.node].append(link)

        def add(key: str, value: Connection) -> None:
            g.links_on_end[key].append(value)

        if a.kind == "fiber" and a.ref:
            add(f"{a.ref}:{a.side}", Connection(link=link, other=b))
        if b.kind == "fiber" and b.ref:
            add(f"{b.ref}:{b.side}", Connection(link=link, other=a))
        for end, other in ((a, b), (b, a)):
            if end.kind in ("cross", "splitter", "device", "mux") and end.ref:
                add(_port_key(end.kind, end.ref, end.side, end.port), Connection(link=link, other=other))

    def order_key(c: Connection) -> tuple:
        sid = c.link.source_id if c.link.source_id is not None else 10**18
        return (sid, c.link.created_at, c.link.id)

    for key, lst in g.links_on_end.items():
        lst.sort(key=order_key)
        g.link_on_end[key] = lst[0]
    return g


def _node_of_end(c: Cable, side: int) -> str:
    return (c.node_a if side == 1 else c.node_b) or ""


def _label_of_end(f: Fiber, side: int) -> str:
    return f.label_a if side == 1 else f.label_b


def _device_port_name(d: Device, port: int) -> str:
    p = d.ports[port - 1] if 0 <= port - 1 < len(d.ports) else None
    if not p:
        return f"{d.name or d.model} · порт {port}"
    label = p.get("label") or ""
    return f"{d.name or d.model} · {p.get('name', '')}" + (f" ({label})" if label else "")


def _splitter_name(s: Splitter) -> str:
    base = s.type or f"{s.inputs}x{s.outputs}"
    return f"делитель {base}" + (f" «{s.label}»" if s.label else "")


def _mux_name(m: Mux) -> str:
    return f"мукс CWDM {len(m.wavelengths)} кан." + (f" «{m.label}»" if m.label else "")


def _across(
    g: OpticalGraph,
    at: str,
    start: EndRef,
    from_link: str,
    passes: list[dict[str, Any]],
    way: dict[str, Any],
) -> dict[str, Any]:
    o = start
    arrived_by = from_link
    for _ in range(64):
        if o.kind == "fiber":
            return {"fiber": o}
        if o.kind == "cross":
            x = g.crosses.get(o.ref or "")
            here = g.links_on_end.get(_port_key("cross", o.ref, o.side, o.port), [])
            lane = 0
            for i, v in enumerate(here):
                if v.link.id == arrived_by:
                    lane = i
                    break
            through_list = g.links_on_end.get(_port_key("cross", o.ref, 3 - o.side, o.port), [])
            through = through_list[lane] if lane < len(through_list) else None
            if not through:
                return {"end": {"node": at, "kind": "cross", "label": x.label if x else "", "port": o.port}}
            arrived_by = through.link.id
            o = through.other
            continue
        if o.kind == "device":
            d = g.devices.get(o.ref or "")
            if d:
                return {
                    "end": {
                        "node": at,
                        "kind": "device",
                        "device": d.id,
                        "label": _device_port_name(d, o.port),
                        "port": o.port,
                    }
                }
            return {"end": {"node": at, "kind": "other", "sourceKind": o.source_kind}}
        if o.kind == "mux":
            m = g.muxes.get(o.ref or "")
            if not m:
                return {"end": {"node": at, "kind": "other", "sourceKind": o.source_kind}}
            if o.side == 2:
                if way["lambda"] is None and 0 <= o.port - 1 < len(m.wavelengths):
                    way["lambda"] = m.wavelengths[o.port - 1]
                if way["lambda"] is not None:
                    way["muxes"].append(
                        {"node": at, "mux": m.id, "name": _mux_name(m), "lambda": way["lambda"]}
                    )
                com = g.link_on_end.get(_port_key("mux", m.id, 1, 1))
                if not com:
                    return {
                        "end": {
                            "node": at,
                            "kind": "mux",
                            "label": _mux_name(m) + " · COM не подключён",
                            "port": 0,
                            "free": True,
                        }
                    }
                arrived_by = com.link.id
                o = com.other
                continue
            if way["lambda"] is None:
                return {
                    "end": {
                        "node": at,
                        "kind": "mux",
                        "label": _mux_name(m),
                        "outputs": len(m.wavelengths),
                    }
                }
            try:
                channel = m.wavelengths.index(way["lambda"]) + 1
            except ValueError:
                return {
                    "end": {
                        "node": at,
                        "kind": "mux",
                        "label": f"{_mux_name(m)} · канала {way['lambda']} нм нет",
                        "port": 0,
                        "free": True,
                    }
                }
            way["muxes"].append(
                {"node": at, "mux": m.id, "name": _mux_name(m), "lambda": way["lambda"]}
            )
            out = g.link_on_end.get(_port_key("mux", m.id, 2, channel))
            if not out:
                return {
                    "end": {
                        "node": at,
                        "kind": "mux",
                        "label": f"{_mux_name(m)} · канал {way['lambda']} нм",
                        "port": channel,
                        "free": True,
                    }
                }
            arrived_by = out.link.id
            o = out.other
            continue
        s = g.splitters.get(o.ref or "") if o.kind == "splitter" else None
        if not s:
            return {"end": {"node": at, "kind": "other", "sourceKind": o.source_kind}}
        if o.side != 2:
            return {
                "end": {
                    "node": at,
                    "kind": "splitter",
                    "label": _splitter_name(s),
                    "port": o.port,
                    "outputs": s.outputs,
                }
            }
        losses = g.types.get(s.type or "")
        loss = losses[o.port - 1] if losses and 0 <= o.port - 1 < len(losses) else None
        passes.append(
            {
                "node": at,
                "splitter": s.id,
                "name": _splitter_name(s),
                "output": o.port,
                "loss": loss,
            }
        )
        input_c: Connection | None = None
        for p in range(1, s.inputs + 1):
            input_c = g.link_on_end.get(_port_key("splitter", s.id, 1, p))
            if input_c:
                break
        if not input_c:
            return {
                "end": {
                    "node": at,
                    "kind": "splitter",
                    "label": _splitter_name(s),
                    "port": 1,
                    "outputs": s.outputs,
                    "free": True,
                }
            }
        arrived_by = input_c.link.id
        o = input_c.other
    return {"end": {"node": at, "kind": "loop"}}


def _walk(
    g: OpticalGraph,
    fiber_id: str,
    side: int,
    seen: set[str],
    limit: int = 2000,
    way: dict[str, Any] | None = None,
) -> dict[str, Any]:
    way = way or {"lambda": None, "muxes": []}
    hops: list[dict[str, Any]] = []
    passes: list[dict[str, Any]] = []
    f = g.fibers[fiber_id]
    s = side
    while True:
        c = g.cables[f.cable_id]
        far = 3 - s
        seen.add(f.id)
        hops.append(
            {
                "cableId": c.id,
                "featureId": c.feature_id,
                "fiberId": f.id,
                "number": f.number,
                "module": f.module,
                "color": f.color,
                "fiberCount": c.fiber_count,
                "from": _node_of_end(c, s),
                "to": _node_of_end(c, far),
                "labelFrom": _label_of_end(f, s),
                "labelTo": _label_of_end(f, far),
            }
        )
        at = _node_of_end(c, far)
        on = g.link_on_end.get(f"{f.id}:{far}")
        if not on:
            return {"hops": hops, "passes": passes, "end": {"node": at, "kind": "open"}}
        nxt = _across(g, at, on.other, on.link.id, passes, way)
        if "end" in nxt:
            return {"hops": hops, "passes": passes, "end": nxt["end"]}
        nf: EndRef = nxt["fiber"]
        if (nf.ref in seen) or len(hops) >= limit:
            return {"hops": hops, "passes": passes, "end": {"node": at, "kind": "loop"}}
        f = g.fibers[nf.ref or ""]
        s = nf.side


def trace_fiber(
    g: OpticalGraph, fiber_id: str, side: int, lambda_nm: int | None = None
) -> dict[str, Any] | None:
    fiber = g.fibers.get(fiber_id)
    if not fiber or side not in (1, 2):
        return None
    cable = g.cables[fiber.cable_id]
    at = _node_of_end(cable, side)
    seen: set[str] = set()
    back: dict[str, Any] = {"lambda": lambda_nm, "muxes": []}
    back_passes: list[dict[str, Any]] = []
    on = g.link_on_end.get(f"{fiber_id}:{side}")
    back_hops: list[dict[str, Any]] = []
    back_end: dict[str, Any] = {"node": at, "kind": "open"}
    back_seen: list[str] = []
    if on:
        nxt = _across(g, at, on.other, on.link.id, back_passes, back)
        if "end" in nxt:
            back_end = nxt["end"]
        elif nxt["fiber"].ref == fiber_id:
            back_end = {"node": at, "kind": "loop"}
        else:
            sset = {fiber_id}
            walked = _walk(g, nxt["fiber"].ref or "", nxt["fiber"].side, sset, 2000, back)
            back_hops = [
                {
                    **h,
                    "from": h["to"],
                    "to": h["from"],
                    "labelFrom": h["labelTo"],
                    "labelTo": h["labelFrom"],
                }
                for h in reversed(walked["hops"])
            ]
            back_end = walked["end"]
            back_passes.extend(walked["passes"])
            back_seen = list(sset)
    for x in back_seen:
        seen.add(x)
    seen.discard(fiber_id)
    way: dict[str, Any] = {"lambda": back["lambda"], "muxes": []}
    forward = _walk(g, fiber_id, side, seen, 2000, way)
    return {
        "at": at,
        "hops": [*back_hops, *forward["hops"]],
        "startHop": len(back_hops),
        "ends": {"back": back_end, "forward": forward["end"]},
        "passes": [*list(reversed(back_passes)), *forward["passes"]],
        "lambda": way["lambda"],
        "muxes": [*list(reversed(back["muxes"])), *way["muxes"]],
    }


def active_device_links(g: OpticalGraph) -> list[dict[str, Any]]:
    """Device-port to device-port lightpaths.

    Each patch on a device port is followed through crosses, splitters and muxes
    until a fiber. The fiber walk then continues to the far end. A patch that
    never reaches a fiber does not produce a link. Each fiber is consumed once,
    so the opposite port does not emit a second copy.
    """
    seen_fibers: set[str] = set()
    edges: list[dict[str, Any]] = []
    for links in g.links_at.values():
        for link in links:
            for end, other in ((link.a, link.b), (link.b, link.a)):
                if end.kind != "device" or not end.ref:
                    continue
                device = g.devices.get(end.ref)
                if not device:
                    continue
                way: dict[str, Any] = {"lambda": None, "muxes": []}
                nxt = _across(g, device.node, other, link.id, [], way)
                fiber = nxt.get("fiber")
                if not isinstance(fiber, EndRef):
                    continue
                fid = fiber.ref
                if not fid or fid in seen_fibers or fid not in g.fibers or fiber.side not in (1, 2):
                    continue
                walked = _walk(g, fid, fiber.side, set(), 2000, way)
                for hop in walked["hops"]:
                    seen_fibers.add(hop["fiberId"])
                far = walked["end"]
                if far.get("kind") != "device" or not far.get("device"):
                    continue
                edges.append(
                    {
                        "a": {"device": device.id, "port": end.port, "node": device.node},
                        "b": {
                            "device": far["device"],
                            "port": far.get("port") or 0,
                            "node": far.get("node") or "",
                        },
                        "hops": walked["hops"],
                    }
                )
    return edges


def active_projection(edges: list[dict[str, Any]]) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """Devices and cables to persist at sync. Geometry is joined later, at read."""
    devices: list[dict[str, str]] = []
    seen_devices: set[str] = set()
    cables: list[dict[str, str]] = []
    seen_cables: set[str] = set()
    for edge in edges:
        for side in ("a", "b"):
            device_id = str(edge[side]["device"] or "")
            node_id = str(edge[side].get("node") or "")
            if not device_id or not node_id or device_id in seen_devices:
                continue
            seen_devices.add(device_id)
            devices.append({"device_id": device_id, "node_id": node_id})
        for hop in edge["hops"]:
            cable_id = str(hop.get("cableId") or "")
            if not cable_id or cable_id in seen_cables:
                continue
            seen_cables.add(cable_id)
            cables.append(
                {
                    "cable_id": cable_id,
                    "node_from": str(hop.get("from") or ""),
                    "node_to": str(hop.get("to") or ""),
                }
            )
    return devices, cables


def cables_between_equipment(cables: Any, terminals: set[str]) -> set[str]:
    """Cable ids on a route between two equipment nodes.

    Passive leaves are removed, so a spur that never reaches a second device
    is dropped. A cable is kept only inside a component that touches at least
    two equipment nodes. Ends come from node_a/node_b, not from line geometry.
    """
    ends: dict[str, tuple[str, str]] = {}
    incident: dict[str, set[str]] = defaultdict(set)
    for cable in cables:
        node_a = getattr(cable, "node_a", None)
        node_b = getattr(cable, "node_b", None)
        cable_id = getattr(cable, "id", None)
        if not node_a or not node_b or node_a == node_b or not cable_id:
            continue
        ends[cable_id] = (node_a, node_b)
        incident[node_a].add(cable_id)
        incident[node_b].add(cable_id)

    alive = set(ends)
    degree = {node: len(ids) for node, ids in incident.items()}
    queue = deque(
        node for node, deg in degree.items() if deg <= 1 and node not in terminals
    )
    while queue:
        node = queue.popleft()
        if node in terminals:
            continue
        live = [cable_id for cable_id in incident[node] if cable_id in alive]
        if len(live) > 1:
            continue
        for cable_id in live:
            alive.remove(cable_id)
            node_a, node_b = ends[cable_id]
            other = node_b if node_a == node else node_a
            degree[node] -= 1
            degree[other] -= 1
            if other not in terminals and degree[other] <= 1:
                queue.append(other)

    parent: dict[str, str] = {}

    def find(node: str) -> str:
        parent.setdefault(node, node)
        root = node
        while parent[root] != root:
            root = parent[root]
        while parent[node] != root:
            nxt = parent[node]
            parent[node] = root
            node = nxt
        return root

    def union(left: str, right: str) -> None:
        root_left, root_right = find(left), find(right)
        if root_left != root_right:
            parent[root_right] = root_left

    for cable_id in alive:
        node_a, node_b = ends[cable_id]
        union(node_a, node_b)

    counted: set[tuple[str, str]] = set()
    terminal_count: dict[str, int] = defaultdict(int)
    for node in terminals:
        if not any(node in ends[cable_id] for cable_id in alive):
            continue
        root = find(node)
        key = (root, node)
        if key in counted:
            continue
        counted.add(key)
        terminal_count[root] += 1

    return {
        cable_id
        for cable_id in alive
        if terminal_count[find(ends[cable_id][0])] >= 2
    }


def active_cable_projection(
    g: OpticalGraph,
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """Devices and cables joined by cable ends, ignoring fiber commutation."""
    terminals = {device.node for device in g.devices.values() if device.node}
    kept = cables_between_equipment(g.cables.values(), terminals)
    cables: list[dict[str, str]] = []
    nodes: set[str] = set()
    for cable in g.cables.values():
        if cable.id not in kept:
            continue
        cables.append(
            {
                "cable_id": cable.id,
                "node_from": cable.node_a or "",
                "node_to": cable.node_b or "",
            }
        )
        if cable.node_a:
            nodes.add(cable.node_a)
        if cable.node_b:
            nodes.add(cable.node_b)
    devices: list[dict[str, str]] = []
    seen: set[str] = set()
    for device in g.devices.values():
        if device.node not in nodes or device.id in seen:
            continue
        seen.add(device.id)
        devices.append({"device_id": device.id, "node_id": device.node})
    return devices, cables


def without_v1(
    v2_devices: list[dict[str, str]],
    v2_cables: list[dict[str, str]],
    v1_devices: list[dict[str, str]],
    v1_cables: list[dict[str, str]],
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """Drop V2 rows already represented in the fiber graph."""
    device_ids = {row["device_id"] for row in v1_devices}
    cable_ids = {row["cable_id"] for row in v1_cables}
    return (
        [row for row in v2_devices if row["device_id"] not in device_ids],
        [row for row in v2_cables if row["cable_id"] not in cable_ids],
    )


def edges_from_projection(
    devices: list[dict[str, str]], cables: list[dict[str, str]]
) -> list[dict[str, Any]]:
    """Rebuild the display input from stored rows, without walking the graph."""
    edges: list[dict[str, Any]] = []
    for device in devices:
        ref = {"device": device["device_id"], "port": 0, "node": device["node_id"]}
        edges.append({"a": ref, "b": ref, "hops": []})
    if cables:
        edges.append(
            {
                "a": {"device": "", "port": 0, "node": ""},
                "b": {"device": "", "port": 0, "node": ""},
                "hops": [
                    {
                        "cableId": cable["cable_id"],
                        "from": cable.get("node_from") or "",
                        "to": cable.get("node_to") or "",
                    }
                    for cable in cables
                ],
            }
        )
    return edges


def _line_parts(geometry: dict[str, Any] | None) -> list[list[list[float]]]:
    if not geometry:
        return []
    kind = geometry.get("type")
    coords = geometry.get("coordinates")
    if kind == "LineString" and isinstance(coords, list):
        return [coords]
    if kind == "MultiLineString" and isinstance(coords, list):
        return [part for part in coords if isinstance(part, list)]
    return []


def assemble_active_features(
    edges: list[dict[str, Any]],
    devices: dict[str, Device],
    node_xy: dict[str, tuple[float, float]],
    node_title: dict[str, str],
    cable_geometry: dict[str, dict[str, Any]],
    color: str = "#e85d04",
) -> dict[str, Any]:
    """Map features: one point per node, one line per cable on those paths."""
    used_devices: list[Device] = []
    seen_dev: set[str] = set()
    cable_ids: list[str] = []
    seen_cables: set[str] = set()
    hop_ends: dict[str, tuple[str, str]] = {}
    for edge in edges:
        for side in ("a", "b"):
            did = edge[side]["device"]
            if did in seen_dev or did not in devices:
                continue
            seen_dev.add(did)
            used_devices.append(devices[did])
        for hop in edge["hops"]:
            cid = hop["cableId"]
            if cid in seen_cables:
                continue
            seen_cables.add(cid)
            cable_ids.append(cid)
            hop_ends[cid] = (hop.get("from") or "", hop.get("to") or "")

    by_node: dict[str, list[Device]] = defaultdict(list)
    for device in used_devices:
        if device.node in node_xy:
            by_node[device.node].append(device)

    features: list[dict[str, Any]] = []
    point_style = {"markerShape": "circle", "iconColor": color, "iconScale": 1.15}
    for node, group in by_node.items():
        lon, lat = node_xy[node]
        place = " ".join((node_title.get(node) or "").split())
        caption = place or _node_caption(group)
        features.append(
            {
                "type": "Feature",
                "id": f"node:{node}",
                "geometry": {"type": "Point", "coordinates": [lon, lat]},
                "properties": {
                    "id": node,
                    "layer_id": "",
                    "kind": "Point",
                    "title": caption,
                    "clickId": node,
                    "showLabel": True,
                    "style": point_style,
                },
            }
        )

    line_style = {"lineColor": color, "lineWidth": 3, "lineOpacity": 0.9}
    for cid in cable_ids:
        parts = _line_parts(cable_geometry.get(cid))
        if not parts:
            a_id, b_id = hop_ends.get(cid, ("", ""))
            if a_id in node_xy and b_id in node_xy and a_id != b_id:
                ax, ay = node_xy[a_id]
                bx, by = node_xy[b_id]
                parts = [[[ax, ay], [bx, by]]]
        for index, part in enumerate(parts):
            if len(part) < 2:
                continue
            features.append(
                {
                    "type": "Feature",
                    "id": f"cab:{cid}:{index}",
                    "geometry": {"type": "LineString", "coordinates": part},
                    "properties": {
                        "id": cid,
                        "layer_id": "",
                        "kind": "LineString",
                        "title": "",
                        "style": line_style,
                    },
                }
            )
    points = sum(1 for f in features if f["geometry"]["type"] == "Point")
    return {
        "type": "FeatureCollection",
        "features": features,
        "truncated": False,
        "thinned": False,
        "meta": {"point_count": points, "line_count": len(features) - points},
    }


def _device_caption(device: Device) -> str:
    raw = device.name or device.model or device.kind or "Устройство"
    return " ".join(str(raw).split())


def _node_caption(group: list[Device]) -> str:
    """Fallback pin text when the node has no title."""
    names: list[str] = []
    seen: set[str] = set()
    for device in group:
        name = _device_caption(device)
        key = name.casefold()
        if not name or key in seen:
            continue
        seen.add(key)
        names.append(name)
    if not names:
        return "Устройство"
    if len(names) <= 2:
        return ", ".join(names)
    return f"{names[0]}, {names[1]} +{len(names) - 2}"


def _note_away(g: OpticalGraph, fiber_id: str, side: int) -> dict[str, str]:
    walked = _walk(g, fiber_id, side, set(), 400)
    for h in walked["hops"]:
        for text in (h["labelFrom"], h["labelTo"]):
            if text:
                return {
                    "text": text,
                    "from": h["from"],
                    "to": h["to"],
                    "end": walked["end"]["node"],
                }
    return {"text": "", "from": "", "to": "", "end": walked["end"]["node"]}


def node_scheme(g: OpticalGraph, node_id: str) -> dict[str, Any] | None:
    node = g.nodes.get(node_id)
    if not node:
        return None

    def title(nid: str) -> str:
        if not nid:
            return "Свободный конец"
        return g.nodes.get(nid, {}).get("title") or ""

    ends = []
    for c in g.cables_at.get(node_id, []):
        for side in (1, 2):
            if _node_of_end(c, side) != node_id:
                continue
            other = _node_of_end(c, 3 - side)
            ends.append(
                {
                    "cableId": c.id,
                    "featureId": c.feature_id,
                    "side": side,
                    "edge": c.edge_a if side == 1 else c.edge_b,
                    "order": c.order_a if side == 1 else c.order_b,
                    "offset": c.offset_a if side == 1 else c.offset_b,
                    "name": c.name,
                    "fiberCount": c.fiber_count,
                    "sourceId": c.source_id,
                    "other": {"id": other, "title": title(other)},
                    "fibers": [
                        {
                            "id": f.id,
                            "number": f.number,
                            "module": f.module,
                            "color": f.color,
                            "position": f.position_a if side == 1 else f.position_b,
                            "label": _label_of_end(f, side),
                            "leadsTo": {
                                "id": (note := _note_away(g, f.id, side))["end"],
                                "title": title(note["end"]),
                            },
                            "note": (
                                {
                                    "text": note["text"],
                                    "between": [title(note["from"]), title(note["to"])],
                                }
                                if note["text"]
                                else None
                            ),
                        }
                        for f in g.fibers_of.get(c.id, [])
                    ],
                }
            )
    crosses = [
        {
            "id": c.id,
            "ports": c.ports,
            "edge": c.edge,
            "x": c.x,
            "y": c.y,
            "label": c.label,
            "connectors": c.connectors,
            "cableSide": c.cable_side,
            "portLabels": c.port_labels,
        }
        for c in g.crosses.values()
        if c.node == node_id
    ]
    splitters = [
        {
            "id": s.id,
            "inputs": s.inputs,
            "outputs": s.outputs,
            "type": s.type,
            "x": s.x,
            "y": s.y,
            "rotation": s.rotation,
            "label": s.label,
            "connectors": s.connectors,
            "portLabels": s.port_labels,
            "losses": g.types.get(s.type or ""),
        }
        for s in g.splitters.values()
        if s.node == node_id
    ]
    devices = [
        {
            "id": d.id,
            "kind": d.kind,
            "model": d.model,
            "name": d.name,
            "host": d.host,
            "ip": d.ip,
            "x": d.x,
            "y": d.y,
            "rotation": d.rotation,
            "flip": d.flip,
            "ports": d.ports,
            "status": d.status,
            "statusAt": d.status_at,
        }
        for d in g.devices.values()
        if d.node == node_id
    ]
    muxes = [
        {
            "id": m.id,
            "wavelengths": m.wavelengths,
            "x": m.x,
            "y": m.y,
            "label": m.label,
            "portLabels": m.port_labels,
        }
        for m in g.muxes.values()
        if m.node == node_id
    ]
    def end_dto(e: EndRef) -> dict[str, Any]:
        return {
            "kind": e.kind,
            "ref": e.ref,
            "side": e.side,
            "port": e.port,
            "sourceKind": e.source_kind,
        }

    links = [
        {
            "id": l.id,
            "a": end_dto(l.a),
            "b": end_dto(l.b),
            "order": f"{(l.source_id if l.source_id is not None else 10**18):016d}:{l.created_at}:{l.id}",
        }
        for l in g.links_at.get(node_id, [])
    ]
    return {
        "node": node,
        "ends": ends,
        "crosses": crosses,
        "splitters": splitters,
        "devices": devices,
        "muxes": muxes,
        "links": links,
    }
