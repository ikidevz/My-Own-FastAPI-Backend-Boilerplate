from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from redis import RedisError

from app.core import store
from app.core.concurrency import ConcurrencyLimit
from app.core.config import get_settings
from app.core.errors import AppError, register_error_handlers
from app.core.idempotency import register_idempotency
from app.core.logging import setup_logging
from app.core.middleware import register_middleware
from app.core.ratelimit import api_limit
from app.core.timeout import Timeout
from app.db.handlers import register_db_error_handlers
from app.db.session import DB, make_engine, ping
from app.features.apikeys.router import router as keys_router
from app.features.auth.audit_router import router as audit_router
from app.features.auth.router import router as auth_router
from app.features.events.router import router as webhooks_router
from app.features.files import storage
from app.features.files.router import router as files_router
from app.features.monitoring.router import router as monitoring_router
from app.features.tenants.router import router as access_router
from app.features.users.router import router as users_router


def create_app() -> FastAPI:
    s = get_settings()
    setup_logging(s.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.engine = make_engine(s.database_url, s.db_statement_timeout_ms)
        app.state.redis = store.connect(s.redis_url)
        if s.uploads_enabled:
            app.state.storage = storage.connect(s)
        yield
        app.state.redis.close()
        app.state.engine.dispose()

    app = FastAPI(title=s.app_name, lifespan=lifespan,
                  docs_url="/docs" if s.debug else None, redoc_url=None,
                  openapi_url="/openapi.json" if s.debug else None)
    register_error_handlers(app)
    register_db_error_handlers(app)
    register_idempotency(app)  # added first, so it runs inside the guard
    app.add_middleware(ConcurrencyLimit, limit=s.max_concurrency)
    # Outside idempotency: a slow request still records its result for the retry.
    app.add_middleware(Timeout, seconds=s.request_timeout_seconds)
    register_middleware(app, s)
    app.add_middleware(CORSMiddleware, allow_origins=s.cors_origins,
                       allow_methods=["*"], allow_headers=["Authorization", "Content-Type", "X-Tenant-Id", "Idempotency-Key", "X-API-Key"])
    for router in (auth_router, users_router, webhooks_router, keys_router, audit_router, access_router):
        app.include_router(router, prefix="/api/v1", dependencies=[Depends(api_limit)])

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/ready")
    def ready(db: DB):
        ping(db)
        try:
            app.state.redis.ping()
        except RedisError:
            raise AppError(503, "unavailable", "Redis unavailable") from None
        return {"status": "ready"}

    app.include_router(monitoring_router)
    if s.uploads_enabled:
        app.include_router(files_router, prefix="/api/v1", dependencies=[Depends(api_limit)])
    return app
