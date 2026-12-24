"""Fabrique d'application FastAPI commune à tous les microservices.

Fournit : logs structurés, format d'erreur uniforme, CORS, journal des requêtes
avec identifiant de corrélation, métriques Prometheus (GET /metrics),
connexion PostgreSQL + migrations, Redis, bus d'événements et endpoint /health
utilisé par les healthchecks Docker et par les sondes du Monitoring Service.
Avec DAPR_ENABLED=true, ajoute les routes /dapr/* appelées par le sidecar.
"""
import logging
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Callable, Optional

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import get_settings
from .dapr import sidecar_ready
from .db import Database
from .errors import install_error_handlers
from .events import EventBus, connect_redis, create_bus, dapr_router
from .logging import setup_logging
from .metrics import record_request, render_metrics
from .state import StateStore, create_state
from .tracing import correlation_id


class ServiceContext:
    """Ressources partagées du service, accessibles via `ctx` dans le code métier."""
    db: Database
    bus: EventBus
    redis: object
    state: StateStore


ctx = ServiceContext()


def create_app(
    title: str,
    description: str,
    migrations_dir: Path,
    on_startup: Optional[Callable[[], None]] = None,
    version: str = "1.0.0",
) -> FastAPI:
    settings = get_settings()
    log = setup_logging(settings.service_name, settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        ctx.db = Database(settings)
        ctx.db.connect()
        ctx.db.migrate(migrations_dir)
        ctx.redis = connect_redis()
        ctx.bus = create_bus(ctx.redis)
        ctx.state = create_state(ctx.redis)
        app.state.bus = ctx.bus
        app.state.redis = ctx.redis
        if on_startup:
            on_startup()
        log.info("Service démarré")
        yield
        ctx.db.close()
        log.info("Service arrêté")

    app = FastAPI(
        title=title, description=description, version=version,
        root_path=settings.root_path, lifespan=lifespan,
        docs_url="/docs", openapi_url="/openapi.json",
    )
    install_error_handlers(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
        allow_credentials=True, allow_methods=["*"], allow_headers=["*"],
    )

    if settings.dapr_enabled:
        app.include_router(dapr_router)

    access = logging.getLogger("access")

    @app.middleware("http")
    async def _observability(request: Request, call_next):
        rid = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:16]
        token = correlation_id.set(rid)
        start = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            correlation_id.reset(token)
        elapsed = time.perf_counter() - start
        path = request.url.path
        if path != "/metrics":
            # Libellé de route modèle (ex. /incidents/{iid}) : évite une explosion de cardinalité
            route = getattr(request.scope.get("route"), "path", None) or "unmatched"
            record_request(settings.service_name, request.method, route, response.status_code, elapsed)
        if path not in ("/health", "/metrics"):
            access.info("requête", extra={"ctx": {
                "rid": rid, "method": request.method, "path": path,
                "status": response.status_code, "ms": round(elapsed * 1000, 1),
            }})
        response.headers["X-Request-ID"] = rid
        return response

    @app.get("/health", tags=["santé"], summary="État du service et de ses dépendances")
    def health():
        db_ok = ctx.db.ping() if getattr(ctx, "db", None) else False
        try:
            redis_ok = bool(ctx.redis.ping())
        except Exception:  # noqa: BLE001
            redis_ok = False
        status = "ok" if db_ok else "degraded"
        body = {"service": settings.service_name, "status": status,
                "checks": {"postgres": db_ok, "redis": redis_ok}}
        if settings.dapr_enabled:
            body["checks"]["dapr"] = sidecar_ready()  # informatif : le sidecar a son propre healthcheck
        return JSONResponse(status_code=200 if db_ok else 503, content=body)

    @app.get("/metrics", include_in_schema=False, summary="Métriques au format Prometheus")
    def metrics():
        body, content_type = render_metrics()
        return Response(content=body, media_type=content_type)

    return app
