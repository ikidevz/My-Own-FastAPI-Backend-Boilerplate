from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.listing import ListParams
from app.db.listing import paginate
from app.features.tenants.models import Membership
from app.features.users.models import User


def get(db: Session, user_id: int) -> User | None:
    return db.get(User, user_id)

def by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email))

def add(db: Session, email: str, password_hash: str) -> User | None:
    """Flushes; the caller commits. None means the row broke a constraint (duplicate email)."""
    user = User(email=email, password_hash=password_hash)
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        return None
    return user

def count_failure(db: Session, user_id: int) -> int:
    # The UPDATE locks the row, so this read is consistent without RETURNING.
    db.execute(update(User).where(User.id == user_id).values(failed_logins=User.failed_logins + 1))
    return db.scalar(select(User.failed_logins).where(User.id == user_id)) or 0

def page(db: Session, tenant_id: str | None, params: ListParams) -> tuple[list[User], int]:
    """tenant_id None means tenancy is off: every user."""
    stmt = select(User)
    if tenant_id is not None:
        stmt = stmt.join(Membership, Membership.user_id == User.id).where(Membership.tenant_id == tenant_id)
    return paginate(db, stmt, params, sortable={"id": User.id, "email": User.email}, search=(User.email,))
