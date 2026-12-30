import hmac

from fastapi import APIRouter, Header, Request, Response

from app.core import metrics
from app.core.cache import cached
from app.core.config import get_settings
from app.core.errors import AppError
from app.db.session import DB
from app.features.monitoring import repository

router = APIRouter(tags=["monitoring"])

@router.get("/metrics")
def scrape(request: Request, db: DB, authorization: str = Header("")) -> Response:
    token = get_settings().metrics_token.get_secret_value()
    if not token or not hmac.compare_digest(authorization.encode(), f"Bearer {token}".encode()):
        raise AppError(404, "not_found", "Not Found")
    store = request.app.state.redis
    gauges = cached(store, "cache:queue_depth", 10, lambda: repository.queue_depth(db))
    gauges["db_pool_checked_out"] = request.app.state.engine.pool.checkedout()
    return Response(metrics.render(store, gauges), media_type="text/plain")
