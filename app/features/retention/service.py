import logging
import time
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.features.retention import repository

log = logging.getLogger("retention")

def purge(db: Session) -> None:
    """Deletes old records. A setting of 0 keeps that kind forever."""
    s, now = get_settings(), int(time.time())
    if days := s.audit_retention_days:
        repository.delete_audit(db, datetime.fromtimestamp(now - days * 86_400, UTC).replace(tzinfo=None))
    if days := s.event_retention_days:
        repository.delete_events(db, now - days * 86_400)
    if days := s.token_retention_days:
        repository.delete_expired(db, now - days * 86_400)
    db.commit()
    log.info("purge complete")
