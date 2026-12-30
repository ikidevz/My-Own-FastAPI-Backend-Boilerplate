from sqlalchemy import select
from sqlalchemy.orm import Session

from app.features.events.models import Delivery, OutboxEvent, Webhook


def publish(db: Session, tenant_id: str, type: str, payload: dict) -> None:
    """No commit: the event is saved together with the change that caused it."""
    db.add(OutboxEvent(tenant_id=tenant_id, type=type, payload=payload))

def add_webhook(db: Session, tenant_id: str, url: str, secret: str) -> Webhook:
    hook = Webhook(tenant_id=tenant_id, url=url, secret=secret)
    db.add(hook)
    return hook

def webhooks(db: Session, tenant_id: str) -> list[Webhook]:
    return list(db.scalars(select(Webhook).where(Webhook.tenant_id == tenant_id)))

def webhook(db: Session, hook_id: int) -> Webhook | None:
    return db.get(Webhook, hook_id)

def event(db: Session, event_id: int) -> OutboxEvent | None:
    return db.get(OutboxEvent, event_id)

def unprocessed(db: Session, limit: int) -> list[OutboxEvent]:
    stmt = select(OutboxEvent).where(OutboxEvent.processed_at.is_(None)).order_by(OutboxEvent.id)
    return list(db.scalars(stmt.limit(limit).with_for_update(skip_locked=True)))

def add_delivery(db: Session, event_id: int, target: str) -> None:
    db.add(Delivery(event_id=event_id, target=target))

def claim(db: Session, now: int, lease: int, limit: int) -> list[Delivery]:
    stmt = select(Delivery).where(Delivery.status == "pending", Delivery.next_attempt_at <= now)
    rows = list(db.scalars(stmt.order_by(Delivery.id).limit(limit).with_for_update(skip_locked=True)))
    for row in rows:
        row.next_attempt_at = now + lease  # hidden from other workers while being sent
    return rows
