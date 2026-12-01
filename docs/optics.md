# Оптика: схема коммутации и трассировка (read-only)

## Задача

На карте mobilemap пользователь смотрит схему коммутации муфты/узла и трассирует волокно. Правок нет.

## Поток данных

1. Sidecar [`optics-dump/`](../optics-dump/) рядом с Postgres tochka-gis отдаёт dump по `map_id` (= `imports.id`).
2. `POST /api/sync` (или CLI sync) при заданных `OPTICS_SOURCE_URL` / `OPTICS_SOURCE_TOKEN` зеркалит dump в локальные `optical_*` (full replace по карте).
3. API:
   - `GET /api/features/{id}` → `optical: true|false`
   - `GET /api/features/{id}/optical` → схема
   - `GET /api/optical/fibers/{id}/trace?side=1|2` → hops + GeoJSON
4. UI: кнопка в карточке → SVG-схема → тап волокна → оранжевый путь на карте.

## Конфиг

См. [`.env.sample`](../.env.sample):

- `OPTICS_SOURCE_URL` — base URL sidecar (через VPN/SSH к хосту GIS)
- `OPTICS_SOURCE_TOKEN` — Bearer
- Нужен `DATABASE_URL` (локальный PostGIS) даже если `DATA_SOURCE=gis` для геометрии

## Sidecar

Инструкция: [`optics-dump/README.md`](../optics-dump/README.md). RO-роль: [`optics-dump/sql/ro_role.sample.sql`](../optics-dump/sql/ro_role.sample.sql).
