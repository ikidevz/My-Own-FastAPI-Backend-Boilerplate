from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.features.events.models import Delivery, OutboxEvent


def queue_depth(db: Session) -> dict[str, int]:
    def count(model, *where) -> int:
        return db.scalar(select(func.count()).select_from(model).where(*where)) or 0

    return {"outbox_unprocessed": count(OutboxEvent, OutboxEvent.processed_at.is_(None)),
            "deliveries_pending": count(Delivery, Delivery.status == "pending"),
            "deliveries_dead": count(Delivery, Delivery.status == "dead")}
