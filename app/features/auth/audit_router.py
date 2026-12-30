from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict

from app.core.config import get_settings
from app.core.listing import ListParams, Page
from app.db.session import DB
from app.features.auth import repository
from app.features.tenants.dependencies import Principal, require
from app.features.tenants.roles import Permission

router = APIRouter(prefix="/audit", tags=["audit"])
Auditor = Annotated[Principal, Depends(require(Permission.AUDIT_READ))]

class AuditRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    at: datetime
    action: str
    user_id: int
    request_id: str | None

@router.get("")
def events(who: Auditor, db: DB, params: Annotated[ListParams, Depends()],
           action: str | None = Query(None, max_length=40)) -> Page[AuditRead]:
    tenant = who.tenant_id if get_settings().multi_tenant else None
    return params.page(*repository.audit_page(db, tenant, params, action))
