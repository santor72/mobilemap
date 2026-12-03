from app.optics.network import build_graph, node_scheme, trace_fiber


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
