"""Database failures become safe responses. Only the error class is logged."""
import logging

from fastapi import FastAPI, Request
from sqlalchemy.exc import IntegrityError, OperationalError, SQLAlchemyError, TimeoutError

from app.core.errors import error_response

log = logging.getLogger("db")
CASES = [(IntegrityError, 409, "conflict", "Conflicts with existing data"),
         (OperationalError, 503, "unavailable", "Database unavailable"),
         (TimeoutError, 503, "unavailable", "Database busy"),
         (SQLAlchemyError, 500, "internal_error", "Internal server error")]

def register_db_error_handlers(app: FastAPI) -> None:
    for error, status, code, message in CASES:
        def handle(_: Request, e: Exception, status=status, code=code, message=message):
            log.error("database error: %s", type(e).__name__)
            return error_response(status, code, message)
        app.add_exception_handler(error, handle)
