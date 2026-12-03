# optics-dump

Read-only HTTP sidecar рядом с Postgres tochka-gis. Отдаёт optical-snapshot карты (`imports.id`) для sync mobilemap. **Не** часть integration API и **не** публикует порт Postgres.

## Запуск

1. Создать RO-роль по [`sql/ro_role.sample.sql`](sql/ro_role.sample.sql).
2. Скопировать [`.env.sample`](.env.sample) → `.env` и заполнить (секреты не коммитить):

```bash
OPTICS_DUMP_DATABASE_URL=postgresql://mobilemap_optics_ro:...@db:5432/tochka_gis
OPTICS_DUMP_TOKEN=...
```

`compose.yml` подставляет `OPTICS_DUMP_DATABASE_URL` в контейнер как `DATABASE_URL`.

3. Подключить к docker-сети БД GIS и поднять:

```bash
docker compose up -d --build
```

Слушает `127.0.0.1:8090`. Доступ с хоста mobilemap — VPN/SSH-туннель/allowlist, не публичный интернет.

## API

| Метод | Назначение |
|---|---|
| `GET /health` | liveness |
| `GET /maps/{map_id}/optical/version` | fingerprint |
| `GET /maps/{map_id}/optical` | полный dump |

Заголовок: `Authorization: Bearer <OPTICS_DUMP_TOKEN>`.
