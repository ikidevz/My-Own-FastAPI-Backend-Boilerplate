import json
import logging
import time

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.core import security
from app.features.events import repository, webhooks
from app.features.events.consumers import CONSUMERS

log = logging.getLogger("relay")
MAX_ATTEMPTS = 5

def fan_out(db: Session) -> None:
    for event in repository.unprocessed(db, 100):
        targets = [f"webhook:{h.id}" for h in repository.webhooks(db, event.tenant_id)]
        targets += [f"consumer:{n}" for n, (kind, _) in CONSUMERS.items() if kind == event.type]
        for target in targets:
            repository.add_delivery(db, event.id, target)
        event.processed_at = int(time.time())
    db.commit()

def _send(db: Session, target: str, event_id: int) -> None:
    event = repository.event(db, event_id)
    if event is None:
        raise LookupError("event is gone")
    kind, name = target.split(":", 1)
    if kind == "consumer":
        CONSUMERS[name][1](event.payload)
    else:
        hook = repository.webhook(db, int(name))
        if hook is None:
            raise LookupError("webhook is gone")
        body = {"id": event.id, "type": event.type, "data": event.payload}
        webhooks.post(hook.url, security.webhook_secret(hook.secret), json.dumps(body).encode())

def dispatch(db: Session) -> None:
    """At least once delivery: receivers should de-duplicate on the event id."""
    due = repository.claim(db, int(time.time()), lease=300, limit=8)
    db.commit()
    for item in due:
        try:
            _send(db, item.target, item.event_id)
            item.status = "done"
        except Exception as e:  # noqa: BLE001 - any failure is retried
            item.attempts += 1
            item.error = type(e).__name__
            item.status = "dead" if item.attempts >= MAX_ATTEMPTS else "pending"
            item.next_attempt_at = int(time.time()) + 30 * 2**item.attempts
            log.warning("delivery %s failed: %s", item.id, item.error)
        db.commit()

def run_once(engine: Engine) -> None:
    with Session(engine, expire_on_commit=False) as db:
        fan_out(db)
        dispatch(db)
