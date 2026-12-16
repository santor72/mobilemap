-- Port links from NOC, matched to map nodes during sync.
-- Coordinates stay on features and are joined when the layer is read.

CREATE TABLE IF NOT EXISTS network_sync_state (
    map_id UUID PRIMARY KEY REFERENCES maps(id) ON DELETE CASCADE,
    built_at TIMESTAMPTZ,
    stats JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE TABLE IF NOT EXISTS network_links (
    map_id UUID NOT NULL REFERENCES maps(id) ON DELETE CASCADE,
    source_node UUID NOT NULL,
    target_node UUID NOT NULL,
    source_int TEXT NOT NULL DEFAULT '',
    target_int TEXT NOT NULL DEFAULT '',
    source_name TEXT NOT NULL DEFAULT '',
    target_name TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (map_id, source_node, target_node, source_int, target_int)
);

CREATE INDEX IF NOT EXISTS network_links_map_id_idx ON network_links(map_id);
