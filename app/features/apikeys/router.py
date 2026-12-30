from typing import Annotated

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field

from app.core.idempotency import NO_REPLAY, idempotent
from app.core.listing import ListParams, Page
from app.db.session import DB
from app.features.apikeys import repository, service
from app.features.tenants.dependencies import Principal, require
from app.features.tenants.roles import Permission

router = APIRouter(prefix="/api-keys", tags=["api-keys"])
manage = require(Permission.API_KEYS_MANAGE)
Manager = Annotated[Principal, Depends(manage)]
Params = Annotated[ListParams, Depends()]

class KeyCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=64)
    permissions: list[Permission] = Field(min_length=1)
    expires_in_days: int = Field(30, ge=1)

class KeyCreated(BaseModel):
    id: int
    key: str

class KeyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    permissions: list[str]
    expires_at: int
    revoked: bool

@router.post("", status_code=201, dependencies=[Depends(idempotent(manage))])
def create(data: KeyCreate, admin: Manager, db: DB, response: Response) -> KeyCreated:
    response.headers[NO_REPLAY] = "1"
    return service.create(db, admin.tenant_id, admin.user_id, admin.permissions, data.name,
                          data.permissions, data.expires_in_days)

@router.get("")
def list_keys(admin: Manager, db: DB, params: Params, revoked: bool | None = None) -> Page[KeyRead]:
    return params.page(*repository.in_tenant(db, admin.tenant_id, params, revoked))

@router.delete("/{key_id}", status_code=204)
def revoke(key_id: int, admin: Manager, db: DB) -> None:
    service.revoke(db, admin.tenant_id, admin.user_id, key_id)
