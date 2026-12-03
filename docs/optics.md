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
   - `GET /api/optical/devices` / `GET /api/maps/{map_id}/optical/devices` → host/ip + lon/lat узла (ETL, напр. NetBox)
4. UI: кнопка в карточке → SVG-схема → тап волокна → оранжевый путь на карте.

### Выгрузка устройств

Устройства остаются частью схемы; на карте отдельных точек нет. Координаты = геометрия узла (`node`).

```http
GET /api/optical/devices?require_ip=true&require_coords=true
GET /api/maps/{map_id}/optical/devices?require_ip=true
Authorization: Basic …
```

Query:

| Параметр | Смысл |
|---|---|
| `map_id` | только на `/optical/devices` — ограничить картой |
| `require_ip` | только строки с непустым `ip` |
| `require_coords` | только строки с `lon`/`lat` |

Поля строки: `id`, `map_id`, `node_id`, `node_title`, `kind`, `model`, `name`, `host`, `ip`, `lon`, `lat`.

## Конфиг

См. [`.env.sample`](../.env.sample):

- `OPTICS_SOURCE_URL` — base URL sidecar (через VPN/SSH к хосту GIS)
- `OPTICS_SOURCE_TOKEN` — Bearer
- Нужен `DATABASE_URL` (локальный PostGIS) даже если `DATA_SOURCE=gis` для геометрии

## Sidecar

Инструкция: [`optics-dump/README.md`](../optics-dump/README.md). RO-роль: [`optics-dump/sql/ro_role.sample.sql`](../optics-dump/sql/ro_role.sample.sql).

Env sidecar: `OPTICS_DUMP_DATABASE_URL` + `OPTICS_DUMP_TOKEN` (см. `optics-dump/.env.sample`); compose прокидывает DSN в контейнер как `DATABASE_URL`.
