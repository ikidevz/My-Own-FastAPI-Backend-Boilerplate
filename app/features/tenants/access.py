"""Who may grant what. Nobody can hand out, change or remove more than they hold."""
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.features.auth import audit
from app.features.tenants import repository, service
from app.features.tenants.roles import ROLES, Permission
from app.features.users import repository as users
from app.features.users.models import User


def permissions_of(db: Session, tenant_id: str, role: str) -> frozenset[Permission]:
    if role in ROLES:
        return ROLES[role]
    row = repository.get_role(db, tenant_id, role)
    return frozenset(Permission(p) for p in row.permissions if p in set(Permission)) if row else frozenset()

def is_platform_admin(user: User | None) -> bool:
    email = get_settings().admin_email.lower()
    return bool(email and user and user.verified and user.email == email)

def _within(actor, *permission_sets) -> None:
    if any(not set(p) <= actor.permissions for p in permission_sets):
        raise AppError(403, "forbidden", "That exceeds your own permissions")

def _keep_an_admin(db: Session, tenant_id: str, role: str) -> None:
    if role == "admin" and get_settings().multi_tenant and repository.count(db, tenant_id, "admin") <= 1:
        raise AppError(409, "last_admin", "A tenant needs at least one admin")

def save_role(db: Session, actor, name: str, permissions: list[Permission]) -> None:
    if name in ROLES:
        raise AppError(409, "built_in", "Built-in roles cannot be changed")
    _within(actor, permissions, permissions_of(db, actor.tenant_id, name))
    if row := repository.get_role(db, actor.tenant_id, name):
        row.permissions = sorted(set(permissions))
    else:
        repository.add_role(db, actor.tenant_id, name, sorted(set(permissions)))
    audit.record(db, "role_saved", actor.user_id, actor.tenant_id)
    db.commit()

def delete_role(db: Session, actor, name: str) -> None:
    row = repository.get_role(db, actor.tenant_id, name)
    if not row:
        raise AppError(404, "not_found", "No such custom role")
    _within(actor, permissions_of(db, actor.tenant_id, name))
    if repository.count(db, actor.tenant_id, name):
        raise AppError(409, "role_in_use", "Reassign its members first")
    repository.remove_role(db, row)
    audit.record(db, "role_deleted", actor.user_id, actor.tenant_id)
    db.commit()

def assign(db: Session, actor, email: str, role: str) -> None:
    user = users.by_email(db, email.lower())
    if not user:
        raise AppError(404, "not_found", "No registered user with that email")
    if role not in ROLES and not repository.get_role(db, actor.tenant_id, role):
        raise AppError(422, "unknown_role", "No such role")
    member = repository.get(db, actor.tenant_id, user.id)
    _within(actor, permissions_of(db, actor.tenant_id, role),
            permissions_of(db, actor.tenant_id, member.role) if member else ())
    if member and role != "admin":
        _keep_an_admin(db, actor.tenant_id, member.role)
    service.set_role(db, actor.tenant_id, user, role)

def remove(db: Session, actor, user_id: int) -> None:
    member = repository.get(db, actor.tenant_id, user_id)
    if not member:
        raise AppError(404, "not_found", "No such member")
    _within(actor, permissions_of(db, actor.tenant_id, member.role))
    _keep_an_admin(db, actor.tenant_id, member.role)
    service.remove_member(db, actor.tenant_id, users.get(db, user_id))

def create_tenant(db: Session, user: User, tenant_id: str) -> None:
    if not is_platform_admin(user):
        raise AppError(403, "forbidden", "Not permitted")
    if repository.count(db, tenant_id):
        raise AppError(409, "conflict", "Tenant exists")
    service.set_role(db, tenant_id, user, "admin")
