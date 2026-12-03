-- Connectivity of active equipment, computed during optical sync.
-- Rows name devices and cables. Coordinates stay on features and are joined at read.

ALTER TABLE optical_sync_state
    ADD COLUMN IF NOT EXISTS active_built_at TIMESTAMPTZ;

CREATE TABLE IF NOT EXISTS optical_active_devices (
    map_id UUID NOT NULL REFERENCES maps(id) ON DELETE CASCADE,
    device_id UUID NOT NULL,
    node_id UUID NOT NULL,
    PRIMARY KEY (map_id, device_id)
);

CREATE TABLE IF NOT EXISTS optical_active_cables (
    map_id UUID NOT NULL REFERENCES maps(id) ON DELETE CASCADE,
    cable_id UUID NOT NULL,
    node_from UUID,
    node_to UUID,
    PRIMARY KEY (map_id, cable_id)
);
