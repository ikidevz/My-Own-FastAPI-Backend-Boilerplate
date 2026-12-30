import logging
import time
from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session

from app.core.config import get_settings


class Base(DeclarativeBase):
    pass

def make_engine(url: str, statement_timeout_ms: int = 0) -> Engine:
    """Only the API passes a statement timeout, so migrations are never cut off."""
    cfg, sqlite = get_settings(), url.startswith("sqlite")
    options: dict = {"pool_pre_ping": True, "hide_parameters": True}
    if sqlite:
        args: dict = {"check_same_thread": False, "timeout": 10}
    else:
        args = {"connect_timeout": 10}
        options |= {"pool_size": cfg.db_pool_size, "max_overflow": cfg.db_max_overflow,
                    "pool_timeout": cfg.db_pool_timeout, "pool_recycle": 1800}
        if statement_timeout_ms and url.startswith("postgresql"):
            args["options"] = f"-c statement_timeout={int(statement_timeout_ms)}"
        elif statement_timeout_ms and url.startswith("mysql"):
            args["init_command"] = f"SET SESSION max_execution_time={int(statement_timeout_ms)}"
    engine = create_engine(url, connect_args=args, **options)
    if sqlite:
        event.listen(engine, "connect", lambda c, _: c.execute("PRAGMA foreign_keys=ON"))
    _log_slow(engine, cfg.db_slow_query_ms)
    return engine

def _log_slow(engine: Engine, limit_ms: int) -> None:
    @event.listens_for(engine, "before_cursor_execute")
    def start(conn, cursor, statement, parameters, context, executemany):
        context.started = time.perf_counter()

    @event.listens_for(engine, "after_cursor_execute")
    def stop(conn, cursor, statement, parameters, context, executemany):
        ms = (time.perf_counter() - context.started) * 1000
        if ms >= limit_ms:  # statement text only, never the values
            logging.getLogger("db").warning("slow query %.0fms %s", ms, statement[:300])

def get_session(request: Request) -> Iterator[Session]:
    with Session(request.app.state.engine, expire_on_commit=False) as session:
        yield session

DB = Annotated[Session, Depends(get_session)]

def ping(db: Session) -> None:
    db.execute(text("SELECT 1"))
