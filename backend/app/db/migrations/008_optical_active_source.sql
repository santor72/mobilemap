-- V1 (fiber paths) and V2 (cable ends) share the active tables.
-- source = v1 is drawn green, source = v2 is the remainder drawn purple.

ALTER TABLE optical_active_devices
    ADD COLUMN IF NOT EXISTS source TEXT NOT NULL DEFAULT 'v1';

ALTER TABLE optical_active_cables
    ADD COLUMN IF NOT EXISTS source TEXT NOT NULL DEFAULT 'v1';
