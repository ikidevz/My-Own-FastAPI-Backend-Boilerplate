from sqlalchemy.orm import Session

from app.core.logging import request_id
from app.features.auth import repository


def record(db: Session, action: str, user_id: int, tenant_id: str | None = None) -> None:
    """Joins the caller's transaction: the change and its record commit together."""
    repository.add_audit(db, action, user_id, tenant_id, request_id.get()[:32])
