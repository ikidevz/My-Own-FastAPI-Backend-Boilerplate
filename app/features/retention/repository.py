from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.features.apikeys.models import ApiKey
from app.features.auth.models import AuditEvent, EmailToken, RefreshToken
from app.features.events.models import Delivery, OutboxEvent


def delete_audit(db: Session, before: datetime) -> None:
    db.execute(delete(AuditEvent).where(AuditEvent.at < before))

def delete_events(db: Session, before: int) -> None:
    """Deliveries cascade. Events with a delivery still pending are kept."""
    pending = select(Delivery.event_id).where(Delivery.status == "pending")
    db.execute(delete(OutboxEvent).where(OutboxEvent.processed_at < before, OutboxEvent.id.not_in(pending)))

def delete_expired(db: Session, before: int) -> None:
    for model in (RefreshToken, EmailToken, ApiKey):
        db.execute(delete(model).where(model.expires_at < before))
