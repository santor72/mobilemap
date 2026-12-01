-- Local mirror of tochka-gis optical graph (read-only sync).

CREATE TABLE IF NOT EXISTS optical_nodes (
    feature_id UUID PRIMARY KEY,
    map_id UUID NOT NULL REFERENCES maps(id) ON DELETE CASCADE,
    width INTEGER NOT NULL DEFAULT 1000,
    height INTEGER NOT NULL DEFAULT 1000,
    source TEXT,
    source_id INTEGER,
    version INTEGER NOT NULL DEFAULT 1,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS optical_nodes_map_id_idx ON optical_nodes(map_id);

CREATE TABLE IF NOT EXISTS optical_cables (
    id UUID PRIMARY KEY,
    map_id UUID NOT NULL REFERENCES maps(id) ON DELETE CASCADE,
    feature_id UUID,
    node_a UUID,
    node_b UUID,
    edge_a INTEGER NOT NULL DEFAULT 1,
    order_a INTEGER,
    offset_a INTEGER,
    edge_b INTEGER NOT NULL DEFAULT 3,
    order_b INTEGER,
    offset_b INTEGER,
    fiber_count INTEGER NOT NULL,
    name TEXT NOT NULL DEFAULT '',
    source TEXT,
    source_id INTEGER,
    version INTEGER NOT NULL DEFAULT 1,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS optical_cables_map_id_idx ON optical_cables(map_id);
CREATE INDEX IF NOT EXISTS optical_cables_node_a_idx ON optical_cables(node_a);
CREATE INDEX IF NOT EXISTS optical_cables_node_b_idx ON optical_cables(node_b);
CREATE INDEX IF NOT EXISTS optical_cables_feature_id_idx ON optical_cables(feature_id);

CREATE TABLE IF NOT EXISTS optical_fibers (
    id UUID PRIMARY KEY,
    map_id UUID NOT NULL REFERENCES maps(id) ON DELETE CASCADE,
    cable_id UUID NOT NULL REFERENCES optical_cables(id) ON DELETE CASCADE,
    number INTEGER NOT NULL,
    module_color INTEGER NOT NULL,
    color INTEGER NOT NULL,
    position_a INTEGER NOT NULL,
    position_b INTEGER NOT NULL,
    label_a TEXT NOT NULL DEFAULT '',
    label_b TEXT NOT NULL DEFAULT '',
    source_id INTEGER,
    UNIQUE (cable_id, number)
);
CREATE INDEX IF NOT EXISTS optical_fibers_map_id_idx ON optical_fibers(map_id);
CREATE INDEX IF NOT EXISTS optical_fibers_cable_id_idx ON optical_fibers(cable_id);

CREATE TABLE IF NOT EXISTS optical_links (
    id UUID PRIMARY KEY,
    map_id UUID NOT NULL REFERENCES maps(id) ON DELETE CASCADE,
    node UUID NOT NULL,
    a_kind TEXT NOT NULL,
    a_ref UUID,
    a_side INTEGER NOT NULL,
    a_port INTEGER NOT NULL DEFAULT 0,
    a_source_kind INTEGER,
    b_kind TEXT NOT NULL,
    b_ref UUID,
    b_side INTEGER NOT NULL,
    b_port INTEGER NOT NULL DEFAULT 0,
    b_source_kind INTEGER,
    source_id INTEGER,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS optical_links_map_id_idx ON optical_links(map_id);
CREATE INDEX IF NOT EXISTS optical_links_node_idx ON optical_links(node);
CREATE INDEX IF NOT EXISTS optical_links_a_ref_idx ON optical_links(a_ref);
CREATE INDEX IF NOT EXISTS optical_links_b_ref_idx ON optical_links(b_ref);

CREATE TABLE IF NOT EXISTS optical_crosses (
    id UUID PRIMARY KEY,
    map_id UUID NOT NULL REFERENCES maps(id) ON DELETE CASCADE,
    node UUID NOT NULL,
    ports INTEGER NOT NULL,
    edge INTEGER NOT NULL DEFAULT 0,
    x INTEGER NOT NULL DEFAULT 0,
    y INTEGER NOT NULL DEFAULT 0,
    label TEXT NOT NULL DEFAULT '',
    connectors JSONB NOT NULL DEFAULT '{}'::jsonb,
    cable_side INTEGER NOT NULL DEFAULT 1,
    port_labels JSONB NOT NULL DEFAULT '{}'::jsonb,
    source TEXT,
    source_id INTEGER
);
CREATE INDEX IF NOT EXISTS optical_crosses_map_id_idx ON optical_crosses(map_id);
CREATE INDEX IF NOT EXISTS optical_crosses_node_idx ON optical_crosses(node);

CREATE TABLE IF NOT EXISTS optical_splitters (
    id UUID PRIMARY KEY,
    map_id UUID NOT NULL REFERENCES maps(id) ON DELETE CASCADE,
    node UUID NOT NULL,
    inputs INTEGER NOT NULL DEFAULT 1,
    outputs INTEGER NOT NULL,
    type TEXT,
    x INTEGER NOT NULL DEFAULT 0,
    y INTEGER NOT NULL DEFAULT 0,
    rotation INTEGER NOT NULL DEFAULT 0,
    label TEXT NOT NULL DEFAULT '',
    connectors JSONB NOT NULL DEFAULT '{}'::jsonb,
    port_labels JSONB NOT NULL DEFAULT '{}'::jsonb,
    source TEXT,
    source_id INTEGER
);
CREATE INDEX IF NOT EXISTS optical_splitters_map_id_idx ON optical_splitters(map_id);
CREATE INDEX IF NOT EXISTS optical_splitters_node_idx ON optical_splitters(node);

CREATE TABLE IF NOT EXISTS optical_devices (
    id UUID PRIMARY KEY,
    map_id UUID NOT NULL REFERENCES maps(id) ON DELETE CASCADE,
    node UUID NOT NULL,
    kind TEXT NOT NULL,
    model TEXT NOT NULL DEFAULT '',
    name TEXT NOT NULL DEFAULT '',
    host TEXT,
    ip TEXT,
    x INTEGER NOT NULL DEFAULT 0,
    y INTEGER NOT NULL DEFAULT 0,
    rotation INTEGER NOT NULL DEFAULT 0,
    flip BOOLEAN NOT NULL DEFAULT false,
    ports JSONB NOT NULL DEFAULT '[]'::jsonb,
    status JSONB NOT NULL DEFAULT '{}'::jsonb,
    status_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS optical_devices_map_id_idx ON optical_devices(map_id);
CREATE INDEX IF NOT EXISTS optical_devices_node_idx ON optical_devices(node);

CREATE TABLE IF NOT EXISTS optical_muxes (
    id UUID PRIMARY KEY,
    map_id UUID NOT NULL REFERENCES maps(id) ON DELETE CASCADE,
    node UUID NOT NULL,
    wavelengths JSONB NOT NULL DEFAULT '[]'::jsonb,
    x INTEGER NOT NULL DEFAULT 0,
    y INTEGER NOT NULL DEFAULT 0,
    label TEXT NOT NULL DEFAULT '',
    port_labels JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS optical_muxes_map_id_idx ON optical_muxes(map_id);
CREATE INDEX IF NOT EXISTS optical_muxes_node_idx ON optical_muxes(node);

CREATE TABLE IF NOT EXISTS optical_splitter_types (
    name TEXT PRIMARY KEY,
    outputs INTEGER NOT NULL,
    losses JSONB NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS optical_sync_state (
    map_id UUID PRIMARY KEY REFERENCES maps(id) ON DELETE CASCADE,
    fingerprint TEXT NOT NULL,
    synced_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    stats JSONB NOT NULL DEFAULT '{}'::jsonb
);
