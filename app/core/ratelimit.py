import time

from fastapi import Request

from app.core.config import get_settings
from app.core.errors import AppError


def _hit(request: Request, bucket: str, limit: int) -> None:
    ip = request.client.host if request.client else "unknown"
    key = f"rate:{bucket}:{ip}:{int(time.time() // 60)}"
    pipe = request.app.state.redis.pipeline()
    pipe.incr(key)
    pipe.expire(key, 60)
    if pipe.execute()[0] > limit:
        raise AppError(429, "rate_limited", "Too many attempts, retry later")

def rate_limit(request: Request) -> None:
    _hit(request, "auth", get_settings().auth_rate_limit)

def api_limit(request: Request) -> None:
    _hit(request, "api", get_settings().rate_limit)
