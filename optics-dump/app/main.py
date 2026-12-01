from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager
from typing import Annotated, Any, AsyncIterator

import asyncpg
from fastapi import Depends, FastAPI, Header, HTTPException, Path, Request
from fastapi.responses import JSONResponse, Response

from app.config import Settings, get_settings
from app.dump import dump_map, dump_version, map_exists

pool: asyncpg.Pool | None = None
log = logging.getLogger("optics-dump")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    global pool
    settings = get_settings()
    pool = await asyncpg.create_pool(
        dsn=settings.database_url,
        min_size=1,
        max_size=4,
        command_timeout=120,
        server_settings={"statement_timeout": "120000"},
    )
    try:
        yield
    finally:
        if pool is not None:
            await pool.close()
            pool = None


app = FastAPI(title="optics-dump", lifespan=lifespan)


@app.middleware("http")
async def access_log(request: Request, call_next):  # type: ignore[no-untyped-def]
    started = time.perf_counter()
    response: Response = await call_next(request)
    elapsed_ms = int((time.perf_counter() - started) * 1000)
    # No response bodies in logs — only path, status, duration, size.
    size = response.headers.get("content-length", "-")
    if response.status_code == 401:
        log.warning(
            "unauthorized path=%s status=%s duration_ms=%s bytes=%s",
            request.url.path,
            response.status_code,
            elapsed_ms,
            size,
        )
    else:
        log.info(
            "path=%s status=%s duration_ms=%s bytes=%s",
            request.url.path,
            response.status_code,
            elapsed_ms,
            size,
        )
    return response


def require_token(
    authorization: Annotated[str | None, Header()] = None,
    settings: Settings = Depends(get_settings),
) -> None:
    expected = settings.optics_dump_token
    if not expected:
        raise HTTPException(status_code=503, detail={"code": "NOT_CONFIGURED", "error": "Token unset"})
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail={"code": "UNAUTHORIZED", "error": "Bearer required"})
    if authorization.removeprefix("Bearer ").strip() != expected:
        raise HTTPException(status_code=401, detail={"code": "UNAUTHORIZED", "error": "Bad token"})


def _pool() -> asyncpg.Pool:
    if pool is None:
        raise HTTPException(status_code=503, detail={"code": "DB_DOWN", "error": "Pool not ready"})
    return pool


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/maps/{map_id}/optical/version")
async def optical_version(
    map_id: Annotated[str, Path(pattern=r"^[0-9a-fA-F-]{36}$")],
    _: None = Depends(require_token),
) -> dict[str, Any]:
    async with _pool().acquire() as conn:
        if not await map_exists(conn, map_id):
            raise HTTPException(status_code=404, detail={"code": "MAP_NOT_FOUND", "error": "Map not found"})
        return await dump_version(conn, map_id)


@app.get("/maps/{map_id}/optical")
async def optical_dump(
    map_id: Annotated[str, Path(pattern=r"^[0-9a-fA-F-]{36}$")],
    _: None = Depends(require_token),
) -> JSONResponse:
    started = time.perf_counter()
    async with _pool().acquire() as conn:
        if not await map_exists(conn, map_id):
            raise HTTPException(status_code=404, detail={"code": "MAP_NOT_FOUND", "error": "Map not found"})
        payload = await dump_map(conn, map_id)
    body = JSONResponse(payload, headers={"Cache-Control": "no-store"})
    # Content-Length set by Starlette when rendering; log counts only.
    counts = {
        "nodes": len(payload.get("nodes") or []),
        "cables": len(payload.get("cables") or []),
        "fibers": len(payload.get("fibers") or []),
        "links": len(payload.get("links") or []),
    }
    log.info(
        "dump map_id=%s duration_ms=%s counts=%s",
        map_id,
        int((time.perf_counter() - started) * 1000),
        counts,
    )
    return body
