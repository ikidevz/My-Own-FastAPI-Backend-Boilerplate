import secrets

from sqlalchemy.orm import Session

from app.core import security
from app.core.errors import AppError
from app.features.auth import audit
from app.features.events import repository, webhooks


def create_webhook(db: Session, tenant_id: str, user_id: int, url: str) -> dict:
    try:
        webhooks.check_url(url)
    except (ValueError, OSError):
        raise AppError(422, "invalid_url", "A public https URL is required") from None
    hook = repository.add_webhook(db, tenant_id, url, secrets.token_hex(32))  # a nonce, not the secret
    audit.record(db, "webhook_created", user_id, tenant_id)
    db.commit()
    return {"id": hook.id, "secret": security.webhook_secret(hook.secret)}

def ping(db: Session, tenant_id: str) -> None:
    repository.publish(db, tenant_id, "ping", {})
    db.commit()
