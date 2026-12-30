import time

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.listing import ListParams
from app.db.listing import paginate
from app.features.auth.models import AuditEvent, EmailToken, RefreshToken


def add_refresh(db: Session, digest: str, user_id: int, expires_at: int) -> None:
    db.add(RefreshToken(digest=digest, user_id=user_id, expires_at=expires_at))

def get_refresh(db: Session, digest: str) -> RefreshToken | None:
    return db.get(RefreshToken, digest)

def _revoke(db: Session, *where) -> int:
    stmt = update(RefreshToken).where(*where, RefreshToken.revoked.is_(False))
    return db.execute(stmt.values(revoked=True)).rowcount

def revoke_one(db: Session, digest: str) -> int:
    return _revoke(db, RefreshToken.digest == digest)

def revoke_all(db: Session, user_id: int) -> int:
    return _revoke(db, RefreshToken.user_id == user_id)

def add_email_token(db: Session, digest: str, user_id: int, purpose: str, expires_at: int) -> None:
    db.add(EmailToken(digest=digest, user_id=user_id, purpose=purpose, expires_at=expires_at))

def consume_email_token(db: Session, digest: str, purpose: str) -> int | None:
    """Single use: only the request whose UPDATE matches gets the user id."""
    stmt = update(EmailToken).where(
        EmailToken.digest == digest, EmailToken.purpose == purpose,
        EmailToken.used.is_(False), EmailToken.expires_at > int(time.time()),
    ).values(used=True)
    if db.execute(stmt).rowcount != 1:
        return None
    return db.scalar(select(EmailToken.user_id).where(EmailToken.digest == digest))

def expire_email_tokens(db: Session, user_id: int, purpose: str) -> None:
    db.execute(update(EmailToken).where(EmailToken.user_id == user_id, EmailToken.purpose == purpose)
               .values(used=True))

def add_audit(db: Session, action: str, user_id: int, tenant_id: str | None, request_id: str) -> None:
    db.add(AuditEvent(action=action, user_id=user_id, tenant_id=tenant_id, request_id=request_id))

def audit_page(db: Session, tenant_id: str | None, params: ListParams, action: str | None):
    stmt = select(AuditEvent)
    if tenant_id is not None:
        stmt = stmt.where(AuditEvent.tenant_id == tenant_id)
    if action:
        stmt = stmt.where(AuditEvent.action == action)
    return paginate(db, stmt, params, sortable={"id": AuditEvent.id, "at": AuditEvent.at},
                    search=(AuditEvent.action,), default="-id")

def sessions(db: Session, user_id: int) -> list[RefreshToken]:
    stmt = select(RefreshToken).where(RefreshToken.user_id == user_id, RefreshToken.revoked.is_(False),
                                      RefreshToken.expires_at > int(time.time()))
    return list(db.scalars(stmt))

def delete_refresh(db: Session, digest: str, user_id: int | None = None) -> int | None:
    """Deleted, not revoked: presenting it later is not treated as theft. Returns the owner."""
    row = db.get(RefreshToken, digest)
    if not row or (user_id is not None and row.user_id != user_id):
        return None
    db.delete(row)
    return row.user_id
