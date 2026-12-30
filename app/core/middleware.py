import logging
import time
import uuid

from fastapi import FastAPI, Request
from redis import RedisError
from starlette.concurrency import run_in_threadpool

from app.core import metrics
from app.core.config import Settings
from app.core.errors import error_response
from app.core.logging import request_id

log = logging.getLogger("http")

def register_middleware(app: FastAPI, settings: Settings) -> None:
    @app.middleware("http")
    async def guard(request: Request, call_next):
        rid = uuid.uuid4().hex
        request_id.set(rid)
        start = time.perf_counter()
        size = request.headers.get("content-length", "0")
        if "transfer-encoding" in request.headers:
            response = error_response(411, "length_required", "Content-Length required")
        elif not size.isdigit() or int(size) > (settings.max_upload_bytes if settings.uploads_enabled
                                             and request.url.path == "/api/v1/files"
                                             else settings.max_body_bytes):
            response = error_response(413, "too_large", "Request body too large")
        else:
            try:
                response = await call_next(request)
            except Exception:
                log.exception("unhandled error")
                response = error_response(500, "internal_error", "Internal server error")
        response.headers.update({
            "X-Request-ID": rid, "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer",
            "Cache-Control": "no-store",
            "Strict-Transport-Security": "max-age=31536000",
        })
        if request.url.path != "/docs":
            response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
        ms = (time.perf_counter() - start) * 1000
        route = getattr(request.scope.get("route"), "path", "unmatched")
        try:
            await run_in_threadpool(metrics.record, request.app.state.redis, request.method,
                                    route, response.status_code, ms / 1000)
        except RedisError:
            log.warning("metrics unavailable")
        log.info("%s %s %s %.1fms", request.method, request.url.path, response.status_code, ms)
        return response
