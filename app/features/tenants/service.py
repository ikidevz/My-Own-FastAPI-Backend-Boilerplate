from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.features.apikeys import repository as keys
from app.features.auth import audit
from app.features.events import repository as events
from app.features.tenants import repository
from app.features.users.models import User


def set_role(db: Session, tenant_id: str, user: User, role: str) -> None:
    member = repository.get(db, tenant_id, user.id)
    if member:
        member.role = role
    else:
        repository.add(db, tenant_id, user.id, role)
        if get_settings().multi_tenant:
            events.publish(db, tenant_id, "member.added", {"user_id": user.id, "email": user.email})
    audit.record(db, f"role_{role}", user.id, tenant_id)
    db.commit()

def remove_member(db: Session, tenant_id: str, user: User) -> bool:
    member = repository.get(db, tenant_id, user.id)
    if not member:
        return False
    repository.remove(db, member)
    keys.revoke_all(db, user.id, tenant_id)
    audit.record(db, "member_removed", user.id, tenant_id)
    db.commit()
    return True
