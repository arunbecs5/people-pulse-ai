import logging
import time
import uuid
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response

from peoplepulse_common.errors import AppError
from peoplepulse_common.settings import Settings, get_settings
from peoplepulse_db.pool import create_pool
from peoplepulse_messaging.outbox import publish_loop
from peoplepulse_obs.logging import configure_logging
from peoplepulse_obs.metrics import LATENCY, REQUESTS, metrics_response

log = logging.getLogger("peoplepulse.http")
Startup = Callable[[FastAPI], Awaitable[None]]


def create_service(
    service_name: str,
    routers: list,
    *,
    startup: Startup | None = None,
    outbox_schema: str | None = None,
    outbox_schemas: list[str] | None = None,
    background: Callable[[FastAPI, object], Awaitable[None]] | None = None,
    backgrounds: list[Callable[[FastAPI, object], Awaitable[None]]] | None = None,
) -> FastAPI:
    settings = get_settings()
    settings.service_name = service_name

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        configure_logging(service_name, settings.log_level)
        pool = await create_pool(settings.database_url)
        app.state.pool = pool
        app.state.settings = settings
        stop = __import__("asyncio").Event()
        tasks = []
        schemas = list(outbox_schemas or [])
        if outbox_schema and outbox_schema not in schemas:
            schemas.append(outbox_schema)
        for schema in schemas:
            tasks.append(__import__("asyncio").create_task(publish_loop(pool, schema, settings.redis_url, stop)))
        if startup:
            await startup(app)
        workers = list(backgrounds or [])
        if background:
            workers.append(background)
        for worker in workers:
            tasks.append(__import__("asyncio").create_task(worker(app, stop)))
        yield
        stop.set()
        for task in tasks:
            task.cancel()
        await pool.close()

    app = FastAPI(title=service_name, version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def observe(request: Request, call_next):
        trace_id = request.headers.get("x-request-id") or str(uuid.uuid4())
        request.state.trace_id = trace_id
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            log.exception("unhandled error", extra={"trace_id": trace_id, "method": request.method, "path": request.url.path})
            raise
        duration = time.perf_counter() - started
        response.headers["X-Request-ID"] = trace_id
        route = request.scope.get("route")
        path = getattr(route, "path", request.url.path)
        REQUESTS.labels(service_name, request.method, path, str(response.status_code)).inc()
        LATENCY.labels(service_name, request.method, path).observe(duration)
        log.info(
            "request",
            extra={
                "trace_id": trace_id,
                "method": request.method,
                "path": path,
                "status": response.status_code,
                "duration_ms": int(duration * 1000),
            },
        )
        return response

    @app.exception_handler(AppError)
    async def app_error(_: Request, exc: AppError):
        return JSONResponse(status_code=exc.status, content={"error": {"code": exc.code, "message": exc.message, "trace_id": _.state.trace_id if hasattr(_.state, "trace_id") else None}})

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=422,
            content={"error": {"code": "validation_error", "message": "Request validation failed", "trace_id": getattr(request.state, "trace_id", None), "details": exc.errors()}},
        )

    @app.get("/health")
    async def health():
        return {"status": "ok", "service": service_name}

    @app.get("/ready")
    async def ready():
        async with app.state.pool.acquire() as conn:
            await conn.fetchval("SELECT 1")
        return {"status": "ready", "service": service_name}

    @app.get("/metrics")
    async def metrics():
        body, content_type = metrics_response()
        return Response(content=body, media_type=content_type)

    for router in routers:
        app.include_router(router)
    return app


def current_settings(request) -> Settings:
    return request.app.state.settings
