-- Run on tochka-gis Postgres as superuser/owner. Replace password before use.
-- Never commit a real password.
-- Replace tochka_gis with the real database name.

CREATE ROLE mobilemap_optics_ro LOGIN PASSWORD 'CHANGE_ME';

GRANT CONNECT ON DATABASE tochka_gis TO mobilemap_optics_ro;
GRANT USAGE ON SCHEMA public TO mobilemap_optics_ro;

GRANT SELECT ON
  optical_nodes,
  optical_cables,
  optical_fibers,
  optical_links,
  optical_crosses,
  optical_splitters,
  optical_devices,
  optical_muxes,
  optical_splitter_types,
  features,
  layers,
  imports
TO mobilemap_optics_ro;
