from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.features.tenants.models import Membership, TenantRole


def get(db: Session, tenant_id: str, user_id: int) -> Membership | None:
    return db.get(Membership, (tenant_id, user_id))

def add(db: Session, tenant_id: str, user_id: int, role: str) -> None:
    db.add(Membership(tenant_id=tenant_id, user_id=user_id, role=role))

def remove(db: Session, member: Membership) -> None:
    db.delete(member)

def get_role(db: Session, tenant_id: str, name: str) -> TenantRole | None:
    return db.get(TenantRole, (tenant_id, name))

def roles(db: Session, tenant_id: str) -> list[TenantRole]:
    return list(db.scalars(select(TenantRole).where(TenantRole.tenant_id == tenant_id).order_by(TenantRole.name)))

def add_role(db: Session, tenant_id: str, name: str, permissions: list[str]) -> None:
    db.add(TenantRole(tenant_id=tenant_id, name=name, permissions=permissions))

def remove_role(db: Session, role: TenantRole) -> None:
    db.delete(role)

def count(db: Session, tenant_id: str, role: str | None = None) -> int:
    stmt = select(func.count()).select_from(Membership).where(Membership.tenant_id == tenant_id)
    return db.scalar(stmt.where(Membership.role == role) if role else stmt) or 0
