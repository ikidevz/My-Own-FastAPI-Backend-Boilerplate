from typing import Annotated

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field

from app.core.idempotency import NO_REPLAY, idempotent
from app.db.session import DB
from app.features.events import service
from app.features.tenants.dependencies import Principal, require
from app.features.tenants.roles import Permission

router = APIRouter(prefix="/webhooks", tags=["webhooks"])
manage = require(Permission.WEBHOOKS_MANAGE)
Manager = Annotated[Principal, Depends(manage)]
once = [Depends(idempotent(manage))]

class WebhookCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    url: str = Field(max_length=500)

class HookCreated(BaseModel):
    id: int
    secret: str

@router.post("", status_code=201, dependencies=once)
def create(data: WebhookCreate, admin: Manager, db: DB, response: Response) -> HookCreated:
    response.headers[NO_REPLAY] = "1"
    return service.create_webhook(db, admin.tenant_id, admin.user_id, data.url)

@router.post("/ping", status_code=202, dependencies=once)
def ping(admin: Manager, db: DB) -> None:
    service.ping(db, admin.tenant_id)
