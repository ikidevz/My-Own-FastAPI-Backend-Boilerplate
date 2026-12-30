import secrets
import time

from sqlalchemy.orm import Session

from app.core import security
from app.core.config import get_settings
from app.core.errors import AppError
from app.features.apikeys import repository
from app.features.auth import audit
from app.features.tenants.roles import KEY_FORBIDDEN, Permission


def create(db: Session, tenant_id: str, user_id: int, held: frozenset[Permission], name: str,
           permissions: list[Permission], days: int) -> dict:
    if not set(permissions) <= held - KEY_FORBIDDEN:
        raise AppError(403, "forbidden", "A key cannot hold that permission")
    if days > get_settings().api_key_max_days:
        raise AppError(422, "too_long", "Expiry exceeds API_KEY_MAX_DAYS")
    raw = "bk_" + secrets.token_urlsafe(32)
    key = repository.add(db, tenant_id=tenant_id, user_id=user_id, name=name, digest=security.digest(raw),
                         permissions=sorted(set(permissions)), expires_at=int(time.time()) + days * 86_400)
    audit.record(db, "api_key_created", user_id, tenant_id)
    db.commit()
    return {"id": key.id, "key": raw}

def revoke(db: Session, tenant_id: str, user_id: int, key_id: int) -> None:
    key = repository.get(db, key_id)
    if not key or key.tenant_id != tenant_id:
        raise AppError(404, "not_found", "No such key")
    key.revoked = True
    audit.record(db, "api_key_revoked", user_id, tenant_id)
    db.commit()
