from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.listing import ListParams
from app.db.listing import paginate
from app.features.apikeys.models import ApiKey


def add(db: Session, **fields) -> ApiKey:
    key = ApiKey(**fields)
    db.add(key)
    return key

def by_digest(db: Session, digest: str) -> ApiKey | None:
    return db.scalar(select(ApiKey).where(ApiKey.digest == digest))

def in_tenant(db: Session, tenant_id: str, params: ListParams, revoked: bool | None) -> tuple[list[ApiKey], int]:
    stmt = select(ApiKey).where(ApiKey.tenant_id == tenant_id)
    if revoked is not None:
        stmt = stmt.where(ApiKey.revoked.is_(revoked))
    return paginate(db, stmt, params, search=(ApiKey.name,),
                    sortable={"id": ApiKey.id, "name": ApiKey.name, "expires_at": ApiKey.expires_at})

def get(db: Session, key_id: int) -> ApiKey | None:
    return db.get(ApiKey, key_id)

def revoke_all(db: Session, user_id: int, tenant_id: str | None = None) -> None:
    stmt = update(ApiKey).where(ApiKey.user_id == user_id)
    if tenant_id is not None:
        stmt = stmt.where(ApiKey.tenant_id == tenant_id)
    db.execute(stmt.values(revoked=True))
