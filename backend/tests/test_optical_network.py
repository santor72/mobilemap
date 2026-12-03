from app.optics.network import (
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


def test_splice_and_trace_two_cables() -> None:
    rows = {
        "nodes": [
            {"feature_id": "n1", "title": "A", "width": 1000, "height": 1000, "version": 1},
            {"feature_id": "n2", "title": "B", "width": 1000, "height": 1000, "version": 1},
            {"feature_id": "n3", "title": "C", "width": 1000, "height": 1000, "version": 1},
        ],
        "cables": [
            {
                "id": "c1",
                "feature_id": None,
                "node_a": "n1",
                "node_b": "n2",
                "edge_a": 1,
                "order_a": 0,
                "offset_a": None,
                "edge_b": 3,
                "order_b": 0,
                "offset_b": None,
                "fiber_count": 1,
                "name": "AB",
                "source_id": None,
            },
            {
                "id": "c2",
                "feature_id": None,
                "node_a": "n2",
                "node_b": "n3",
                "edge_a": 1,
                "order_a": 0,
                "offset_a": None,
                "edge_b": 3,
                "order_b": 0,
                "offset_b": None,
                "fiber_count": 1,
                "name": "BC",
                "source_id": None,
            },
        ],
        "fibers": [
            {
                "id": "f1",
                "cable_id": "c1",
                "number": 1,
                "module_color": 1,
                "color": 2,
                "position_a": 1,
                "position_b": 1,
                "label_a": "",
                "label_b": "к C",
            },
            {
                "id": "f2",
                "cable_id": "c2",
                "number": 1,
                "module_color": 1,
                "color": 2,
                "position_a": 1,
                "position_b": 1,
                "label_a": "",
                "label_b": "",
            },
        ],
        "links": [
            {
                "id": "l1",
                "node": "n2",
                "a_kind": "fiber",
                "a_ref": "f1",
                "a_side": 2,
                "a_port": 0,
                "a_source_kind": None,
                "b_kind": "fiber",
                "b_ref": "f2",
                "b_side": 1,
                "b_port": 0,
                "b_source_kind": None,
                "source_id": None,
                "created_at": "2026-01-01T00:00:00+00:00",
            }
        ],
        "crosses": [],
        "splitters": [],
        "devices": [],
        "muxes": [],
        "types": [],
    }
    g = build_graph(rows)
    scheme = node_scheme(g, "n2")
    assert scheme is not None
    assert len(scheme["ends"]) == 2
    assert len(scheme["links"]) == 1

    traced = trace_fiber(g, "f1", 1)
    assert traced is not None
    assert len(traced["hops"]) == 2
    assert traced["hops"][0]["from"] == "n1"
    assert traced["hops"][-1]["to"] == "n3"
    assert traced["ends"]["forward"]["kind"] == "open"


def test_build_graph_parses_jsonb_strings() -> None:
    """asyncpg returns JSONB as str unless a codec is registered."""
    rows = {
        "nodes": [
            {"feature_id": "n1", "title": "A", "width": 1000, "height": 1000, "version": 1},
        ],
        "cables": [],
        "fibers": [],
        "links": [],
        "crosses": [
            {
                "id": "x1",
                "node": "n1",
                "ports": 2,
                "edge": 0,
                "x": 10,
                "y": 20,
                "label": "",
                "connectors": '{"1:1": 1011, "2:1": 1011}',
                "cable_side": 1,
                "port_labels": "{}",
            }
        ],
        "splitters": [],
        "devices": [
            {
                "id": "d1",
                "node": "n1",
                "kind": "switch",
                "model": "",
                "name": "sw",
                "host": None,
                "ip": None,
                "x": 0,
                "y": 0,
                "rotation": 0,
                "flip": False,
                "ports": "[]",
                "status": "{}",
                "status_at": None,
            }
        ],
        "muxes": [
            {
                "id": "m1",
                "node": "n1",
                "wavelengths": "[1310, 1550]",
                "x": 0,
                "y": 0,
                "label": "",
                "port_labels": "{}",
            }
        ],
        "types": [{"name": "1x2", "losses": "[3.5, 3.5]"}],
    }
    g = build_graph(rows)
    assert g.crosses["x1"].connectors == {"1:1": 1011, "2:1": 1011}
    assert g.devices["d1"].ports == []
    assert g.muxes["m1"].wavelengths == [1310, 1550]
    assert g.types["1x2"] == [3.5, 3.5]


def _node(fid: str, title: str) -> dict:
    return {"feature_id": fid, "title": title, "width": 1000, "height": 1000, "version": 1}


def _cable(cid: str, a: str, b: str) -> dict:
    return {
        "id": cid,
        "feature_id": None,
        "node_a": a,
        "node_b": b,
        "edge_a": 1,
        "order_a": 0,
        "offset_a": None,
        "edge_b": 3,
        "order_b": 0,
        "offset_b": None,
        "fiber_count": 1,
        "name": cid,
        "source_id": None,
    }


def _fiber(fid: str, cable: str) -> dict:
    return {
        "id": fid,
        "cable_id": cable,
        "number": 1,
        "module_color": 1,
        "color": 2,
        "position_a": 1,
        "position_b": 1,
        "label_a": "",
        "label_b": "",
    }


def _device(did: str, node: str, name: str) -> dict:
    return {
        "id": did,
        "node": node,
        "kind": "switch",
        "model": "",
        "name": name,
        "host": None,
        "ip": None,
        "x": 0,
        "y": 0,
        "rotation": 0,
        "flip": False,
        "ports": [{"name": "1"}, {"name": "2"}],
        "status": {},
        "status_at": None,
    }


def _link(lid: str, node: str, a: tuple, b: tuple) -> dict:
    return {
        "id": lid,
        "node": node,
        "a_kind": a[0],
        "a_ref": a[1],
        "a_side": a[2],
        "a_port": a[3],
        "a_source_kind": None,
        "b_kind": b[0],
        "b_ref": b[1],
        "b_side": b[2],
        "b_port": b[3],
        "b_source_kind": None,
        "source_id": None,
        "created_at": "2026-01-01T00:00:00+00:00",
    }


def _graph(**parts) -> OpticalGraph:
    rows = {
        "nodes": parts.get("nodes") or [],
        "cables": parts.get("cables") or [],
        "fibers": parts.get("fibers") or [],
        "links": parts.get("links") or [],
        "crosses": parts.get("crosses") or [],
        "splitters": [],
        "devices": parts.get("devices") or [],
        "muxes": [],
        "types": [],
    }
    return build_graph(rows)


def test_active_links_follow_patch_through_cross_to_fiber() -> None:
    g = _graph(
        nodes=[_node("n1", "A"), _node("n2", "B")],
        cables=[_cable("c1", "n1", "n2")],
        fibers=[_fiber("f1", "c1")],
        devices=[_device("d1", "n1", "sw1"), _device("d2", "n2", "sw2")],
        crosses=[
            {
                "id": "x1",
                "node": "n1",
                "ports": 1,
                "edge": 0,
                "x": 0,
                "y": 0,
                "label": "",
                "connectors": {},
                "cable_side": 1,
                "port_labels": {},
            }
        ],
        links=[
            _link("p1", "n1", ("device", "d1", 1, 1), ("cross", "x1", 2, 1)),
            _link("p2", "n1", ("cross", "x1", 1, 1), ("fiber", "f1", 1, 0)),
            _link("p3", "n2", ("fiber", "f1", 2, 0), ("device", "d2", 1, 1)),
        ],
    )
    edges = active_device_links(g)
    assert len(edges) == 1
    pair = {edges[0]["a"]["device"], edges[0]["b"]["device"]}
    assert pair == {"d1", "d2"}
    assert [h["cableId"] for h in edges[0]["hops"]] == ["c1"]


def test_active_links_skip_device_patch_without_fiber() -> None:
    g = _graph(
        nodes=[_node("n1", "A")],
        devices=[_device("d1", "n1", "sw1"), _device("d2", "n1", "sw2")],
        links=[_link("p1", "n1", ("device", "d1", 1, 1), ("device", "d2", 1, 1))],
    )
    assert active_device_links(g) == []


def test_active_links_follow_each_cord_on_a_port() -> None:
    g = _graph(
        nodes=[_node("n1", "A"), _node("n2", "B")],
        cables=[_cable("c1", "n1", "n2"), _cable("c2", "n1", "n2")],
        fibers=[_fiber("f1", "c1"), _fiber("f2", "c2")],
        devices=[_device("d1", "n1", "sw1"), _device("d2", "n2", "sw2")],
        links=[
            _link("p1", "n1", ("device", "d1", 1, 1), ("fiber", "f1", 1, 0)),
            _link("p2", "n1", ("device", "d1", 1, 1), ("fiber", "f2", 1, 0)),
            _link("p3", "n2", ("fiber", "f1", 2, 0), ("device", "d2", 1, 1)),
            _link("p4", "n2", ("fiber", "f2", 2, 0), ("device", "d2", 1, 2)),
        ],
    )
    edges = active_device_links(g)
    assert len(edges) == 2
    cables = {h["cableId"] for e in edges for h in e["hops"]}
    assert cables == {"c1", "c2"}


def test_assemble_draws_device_points_and_one_cable() -> None:
    g = _graph(
        nodes=[_node("n1", "A"), _node("n2", "B")],
        cables=[_cable("c1", "n1", "n2")],
        fibers=[_fiber("f1", "c1")],
        devices=[_device("d1", "n1", "sw1"), _device("d2", "n2", "olt")],
        links=[
            _link("p1", "n1", ("device", "d1", 1, 1), ("fiber", "f1", 1, 0)),
            _link("p2", "n2", ("fiber", "f1", 2, 0), ("device", "d2", 1, 1)),
        ],
    )
    edges = active_device_links(g)
    collection = assemble_active_features(
        edges,
        g.devices,
        {"n1": (30.0, 60.0), "n2": (30.1, 60.1)},
        {"n1": "A", "n2": "B"},
        {"c1": {"type": "LineString", "coordinates": [[30.0, 60.0], [30.1, 60.1]]}},
    )
    kinds = [f["geometry"]["type"] for f in collection["features"]]
    assert kinds.count("Point") == 2
    assert kinds.count("LineString") == 1
    points = [f for f in collection["features"] if f["geometry"]["type"] == "Point"]
    assert {p["properties"]["clickId"] for p in points} == {"n1", "n2"}
    assert all(p["properties"]["showLabel"] for p in points)
    assert {p["properties"]["title"] for p in points} == {"A", "B"}
    assert {tuple(p["geometry"]["coordinates"]) for p in points} == {
        (30.0, 60.0),
        (30.1, 60.1),
    }


def test_assemble_one_label_per_node() -> None:
    g = _graph(
        nodes=[_node("n1", "Точка 538 - длинное имя")],
        devices=[
            _device("d1", "n1", "SKL104"),
            _device("d2", "n1", "SKL104-2"),
            _device("d3", "n1", "OLT"),
        ],
    )
    collection = assemble_active_features(
        edges_from_projection(
            [
                {"device_id": "d1", "node_id": "n1"},
                {"device_id": "d2", "node_id": "n1"},
                {"device_id": "d3", "node_id": "n1"},
            ],
            [],
        ),
        g.devices,
        {"n1": (37.5, 55.3)},
        {"n1": "Точка 538 - длинное имя"},
        {},
    )
    points = [f for f in collection["features"] if f["geometry"]["type"] == "Point"]
    assert len(points) == 1
    assert points[0]["geometry"]["coordinates"] == [37.5, 55.3]
    assert points[0]["properties"]["title"] == "Точка 538 - длинное имя"
    assert points[0]["properties"]["clickId"] == "n1"
    untitled = assemble_active_features(
        edges_from_projection(
            [
                {"device_id": "d1", "node_id": "n1"},
                {"device_id": "d2", "node_id": "n1"},
                {"device_id": "d3", "node_id": "n1"},
            ],
            [],
        ),
        g.devices,
        {"n1": (37.5, 55.3)},
        {"n1": ""},
        {},
    )
    blank = [f for f in untitled["features"] if f["geometry"]["type"] == "Point"]
    assert blank[0]["properties"]["title"] == "SKL104, SKL104-2 +1"


def test_projection_roundtrip_keeps_devices_and_cables() -> None:
    g = _graph(
        nodes=[_node("n1", "A"), _node("n2", "B")],
        cables=[_cable("c1", "n1", "n2")],
        fibers=[_fiber("f1", "c1")],
        devices=[_device("d1", "n1", "sw1"), _device("d2", "n2", "olt")],
        links=[
            _link("p1", "n1", ("device", "d1", 1, 1), ("fiber", "f1", 1, 0)),
            _link("p2", "n2", ("fiber", "f1", 2, 0), ("device", "d2", 1, 1)),
        ],
    )
    devices, cables = active_projection(active_device_links(g))
    assert {row["device_id"] for row in devices} == {"d1", "d2"}
    assert cables == [{"cable_id": "c1", "node_from": "n1", "node_to": "n2"}]
    restored = assemble_active_features(
        edges_from_projection(devices, cables),
        g.devices,
        {"n1": (30.0, 60.0), "n2": (30.1, 60.1)},
        {"n1": "A", "n2": "B"},
        {},
    )
    lines = [f for f in restored["features"] if f["geometry"]["type"] == "LineString"]
    assert len(lines) == 1
    assert lines[0]["geometry"]["coordinates"] == [[30.0, 60.0], [30.1, 60.1]]


def test_cable_graph_keeps_route_between_devices_and_drops_spur() -> None:
    g = _graph(
        nodes=[
            _node("t1", "A"),
            _node("m", "Муфта"),
            _node("t2", "B"),
            _node("dead", "Тупик"),
        ],
        cables=[
            _cable("c1", "t1", "m"),
            _cable("c2", "m", "t2"),
            _cable("c3", "m", "dead"),
        ],
        devices=[_device("d1", "t1", "sw1"), _device("d2", "t2", "sw2")],
    )
    devices, cables = active_cable_projection(g)
    assert {row["cable_id"] for row in cables} == {"c1", "c2"}
    assert {row["device_id"] for row in devices} == {"d1", "d2"}


def test_v2_remainder_drops_cables_and_devices_already_in_v1() -> None:
    v1_devices = [{"device_id": "d1", "node_id": "t1"}]
    v1_cables = [{"cable_id": "c1", "node_from": "t1", "node_to": "t2"}]
    v2_devices = [
        {"device_id": "d1", "node_id": "t1"},
        {"device_id": "d2", "node_id": "t2"},
    ]
    v2_cables = [
        {"cable_id": "c1", "node_from": "t1", "node_to": "m"},
        {"cable_id": "c2", "node_from": "m", "node_to": "t2"},
    ]
    devices, cables = without_v1(v2_devices, v2_cables, v1_devices, v1_cables)
    assert devices == [{"device_id": "d2", "node_id": "t2"}]
    assert [row["cable_id"] for row in cables] == ["c2"]
