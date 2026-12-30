"""One-off cleanup for hosts without the worker: python -m app.purge"""
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import setup_logging
from app.db.session import make_engine
from app.features.retention import service
from app.features.users import models as _users  # noqa: F401

if __name__ == "__main__":
    setup_logging(get_settings().log_level)
    with Session(make_engine(get_settings().database_url)) as db:
        service.purge(db)
