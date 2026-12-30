import asyncio
from typing import ClassVar

from arq import cron
from arq.connections import RedisSettings
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import setup_logging
from app.db.session import make_engine
from app.features.events import relay
from app.features.retention import service as retention
from app.features.users import models as _users  # noqa: F401


async def outbox_relay(ctx: dict) -> None:
    await asyncio.to_thread(relay.run_once, ctx["engine"])

def _purge(engine) -> None:
    with Session(engine) as db:
        retention.purge(db)

async def purge_old(ctx: dict) -> None:
    await asyncio.to_thread(_purge, ctx["engine"])

async def startup(ctx: dict) -> None:
    setup_logging(get_settings().log_level)
    ctx["engine"] = make_engine(get_settings().database_url)

async def shutdown(ctx: dict) -> None:
    ctx["engine"].dispose()

class WorkerSettings:
    cron_jobs: ClassVar = [cron(outbox_relay, second=set(range(0, 60, 10))),
                           cron(purge_old, hour=3, minute=0)]
    max_jobs = 1  # one relay or purge at a time per worker
    on_startup, on_shutdown = startup, shutdown
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
