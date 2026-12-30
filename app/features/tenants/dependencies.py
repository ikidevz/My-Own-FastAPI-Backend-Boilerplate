import logging
import time
from dataclasses import dataclass
from functools import cache
from typing import Annotated

from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.core import security
from app.core.config import get_settings
from app.core.errors import AppError
from app.db.session import DB
from app.features.apikeys import repository as keys
from app.features.auth.dependencies import bearer, current_user
from app.features.tenants import access, repository
from app.features.tenants.roles import DEFAULT_TENANT, KEY_FORBIDDEN, ROLES, Permission
from app.features.users import repository as users

log = logging.getLogger("rbac")

@dataclass
class Principal:
    user_id: int
    tenant_id: str
    permissions: frozenset[Permission]

def _granted(db: Session, tenant_id: str, user_id: int) -> frozenset[Permission]:
    member = repository.get(db, tenant_id, user_id)
    if not member and get_settings().multi_tenant:
        raise AppError(403, "forbidden", "Not permitted")
    if not get_settings().multi_tenant and access.is_platform_admin(users.get(db, user_id)):
        return ROLES["admin"]
    return access.permissions_of(db, tenant_id, member.role if member else "user")

def principal(db: DB, cred: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
              x_api_key: Annotated[str | None, Header(max_length=100)] = None,
              x_tenant_id: Annotated[str | None, Header(max_length=64)] = None) -> Principal:
    multi = get_settings().multi_tenant
    if x_api_key:
        key = keys.by_digest(db, security.digest(x_api_key))
        if not key or key.revoked or key.expires_at <= time.time():
            raise AppError(401, "unauthorized", "Authentication required")
        if multi and x_tenant_id not in (None, key.tenant_id):
            raise AppError(403, "forbidden", "Not permitted")
        # Never more than the creator holds today, and never key management.
        allowed = _granted(db, key.tenant_id, key.user_id) & set(key.permissions)
        return Principal(key.user_id, key.tenant_id, allowed - KEY_FORBIDDEN)
    user = current_user(db, cred)
    tenant = x_tenant_id if multi else DEFAULT_TENANT
    if not tenant:
        raise AppError(400, "tenant_required", "X-Tenant-Id header required")
    return Principal(user.id, tenant, _granted(db, tenant, user.id))

@cache  # one function per permission, so FastAPI checks it once per request
def require(permission: Permission):
    def check(who: Annotated[Principal, Depends(principal)]) -> Principal:
        if permission not in who.permissions:
            log.warning("denied user_id=%s permission=%s", who.user_id, permission)
            raise AppError(403, "forbidden", "Not permitted")
        return who
    return check
