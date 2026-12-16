from app.topology.match import (
    assemble_network_features,
    join_noc_url,
    match_topology,
    norm_ip,
)


def _equipment() -> list[dict]:
    return [
        {
            "node_id": "n-a",
            "ip": "10.5.0.122",
            "node_title": "Дружба",
            "lon": 37.1,
            "lat": 55.1,
        },
        {
            "node_id": "n-b",
            "ip": "10.5.0.200",
            "node_title": "Чехова",
            "lon": 37.4,
            "lat": 55.4,
        },
        {
            "node_id": "n-c",
            "ip": "10.1.1.1",
            "node_title": "Без связей",
            "lon": 37.9,
            "lat": 55.9,
        },
    ]


def _payload() -> dict:
    return {
        "nodes": {
            "70": {"id": "70", "ip": "10.5.0.122", "name": "OLT_DruzhbaSM"},
            "69": {"id": "69", "ip": "10.5.0.200", "name": "OLT_IM_Chehova"},
            "15": {"id": "15", "ip": "10.9.9.9", "name": "OLT_Unknown"},
            "16": {"id": "16", "ip": "", "name": "NoIP"},
        },
        "links": [
            {
                "source": "70",
                "target": "69",
                "source_int": "GigaEthernet0/5",
                "target_int": "GigaEthernet0/5",
            },
            {
                "source": "70",
                "target": "69",
                "source_int": "GigaEthernet0/6",
                "target_int": "GigaEthernet0/6",
            },
            {
                "source": "70",
                "target": "15",
                "source_int": "GigaEthernet0/1",
                "target_int": "GigaEthernet0/1",
            },
            {
                "source": "15",
                "target": "16",
                "source_int": "Eth0",
                "target_int": "Eth1",
            },
        ],
    }


def test_norm_ip_strips_mask_and_space() -> None:
    assert norm_ip(" 10.5.0.122/32 ") == "10.5.0.122"
    assert norm_ip(None) == ""


def test_join_noc_url() -> None:
    assert join_noc_url("https://noc.example/api/", "topology") == (
        "https://noc.example/api/topology"
    )
    assert join_noc_url("https://noc.example", "/v1/topology") == (
        "https://noc.example/v1/topology"
    )


def test_drops_unmatched_nodes_and_their_links() -> None:
    matched = match_topology(_payload(), _equipment())
    assert len(matched.links) == 2
    assert {link.source_node for link in matched.links} == {"n-a"}
    assert {link.target_node for link in matched.links} == {"n-b"}
    assert matched.stats["unmatched_nodes"] == 2
    assert matched.stats["matched_nodes"] == 2
    assert matched.stats["dropped_links"] == 2
    assert "n-c" not in matched.coords


def test_parallel_ports_become_one_line() -> None:
    matched = match_topology(_payload(), _equipment())
    collection = assemble_network_features(matched.links, matched.coords, matched.titles)
    lines = [f for f in collection["features"] if f["geometry"]["type"] == "LineString"]
    points = [f for f in collection["features"] if f["geometry"]["type"] == "Point"]
    assert len(lines) == 1
    assert len(points) == 2
    assert collection["meta"]["link_count"] == 2
    hint = lines[0]["properties"]["hint"]
    assert "OLT_DruzhbaSM GigaEthernet0/5 → OLT_IM_Chehova GigaEthernet0/5" in hint
    assert "GigaEthernet0/6" in hint
    assert lines[0]["geometry"]["coordinates"] == [[37.1, 55.1], [37.4, 55.4]]
    assert points[0]["properties"]["title"] == "Дружба"
    assert points[0]["properties"]["clickId"] == "n-a"


def test_ambiguous_ip_is_ignored() -> None:
    equipment = _equipment() + [
        {
            "node_id": "n-a2",
            "ip": "10.5.0.122",
            "node_title": "Дружба-2",
            "lon": 38.0,
            "lat": 56.0,
        }
    ]
    matched = match_topology(_payload(), equipment)
    assert matched.stats["ambiguous_nodes"] == 1
    assert matched.links == []


def test_same_ip_on_one_node_is_one_place() -> None:
    equipment = _equipment() + [
        {
            "node_id": "n-a",
            "ip": "10.5.0.122",
            "node_title": "Дружба",
            "lon": 37.1,
            "lat": 55.1,
        }
    ]
    matched = match_topology(_payload(), equipment)
    assert len(matched.links) == 2


def test_link_inside_one_node_is_dropped() -> None:
    payload = {
        "nodes": {
            "1": {"id": "1", "ip": "10.0.0.1", "name": "A"},
            "2": {"id": "2", "ip": "10.0.0.1", "name": "A-alias"},
        },
        "links": [{"source": 1, "target": 2, "source_int": "Gi0/1", "target_int": "Gi0/2"}],
    }
    equipment = [
        {"node_id": "n-a", "ip": "10.0.0.1", "node_title": "A", "lon": 30.0, "lat": 60.0}
    ]
    matched = match_topology(payload, equipment)
    assert matched.links == []
    assert matched.stats["dropped_links"] == 1
    assert matched.stats["matched_nodes"] == 2


def test_list_shaped_nodes() -> None:
    payload = {
        "nodes": [
            {"id": "70", "ip": "10.5.0.122", "name": "OLT_DruzhbaSM"},
            {"id": "69", "ip": "10.5.0.200", "name": "OLT_IM_Chehova"},
        ],
        "links": [
            {
                "source": "70",
                "target": "69",
                "source_int": "Gi0/1",
                "target_int": "Gi0/1",
            }
        ],
    }
    matched = match_topology(payload, _equipment())
    assert len(matched.links) == 1
    assert matched.links[0].source_name == "OLT_DruzhbaSM"
