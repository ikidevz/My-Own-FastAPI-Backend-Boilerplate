from typing import Annotated

from fastapi import APIRouter, Depends, Path
from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.db.session import DB
from app.features.auth.dependencies import CurrentUser
from app.features.tenants import access, repository
from app.features.tenants.dependencies import Principal, require
from app.features.tenants.roles import ROLES, Permission

router = APIRouter(tags=["access"])
Roles = Annotated[Principal, Depends(require(Permission.ROLES_MANAGE))]
Members = Annotated[Principal, Depends(require(Permission.MEMBERS_MANAGE))]
RoleName = Annotated[str, Path(pattern=r"^[a-z][a-z0-9_-]{1,29}$")]

class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")

class RoleWrite(Strict):
    permissions: list[Permission]

class MemberWrite(Strict):
    email: EmailStr
    role: str = Field(max_length=30)

class TenantCreate(Strict):
    id: str = Field(pattern=r"^[a-z0-9-]{1,64}$")

@router.get("/permissions")
def permissions(who: Roles) -> list[Permission]:
    return list(Permission)

@router.get("/roles")
def roles(who: Roles, db: DB) -> dict[str, list[str]]:
    custom = {r.name: r.permissions for r in repository.roles(db, who.tenant_id)}
    return {name: sorted(p) for name, p in ROLES.items()} | custom

@router.put("/roles/{name}", status_code=204)
def save_role(name: RoleName, data: RoleWrite, who: Roles, db: DB) -> None:
    access.save_role(db, who, name, data.permissions)

@router.delete("/roles/{name}", status_code=204)
def delete_role(name: RoleName, who: Roles, db: DB) -> None:
    access.delete_role(db, who, name)

@router.put("/members", status_code=204)
def assign(data: MemberWrite, who: Members, db: DB) -> None:
    access.assign(db, who, data.email, data.role)

@router.delete("/members/{user_id}", status_code=204)
def remove(user_id: int, who: Members, db: DB) -> None:
    access.remove(db, who, user_id)

@router.post("/tenants", status_code=201)
def create_tenant(data: TenantCreate, user: CurrentUser, db: DB) -> TenantCreate:
    access.create_tenant(db, user, data.id)
    return data
