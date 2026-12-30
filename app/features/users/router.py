from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.config import get_settings
from app.core.listing import ListParams, Page
from app.db.session import DB
from app.features.auth.dependencies import CurrentUser
from app.features.tenants.dependencies import Principal, require
from app.features.tenants.roles import Permission
from app.features.users import repository
from app.features.users.schemas import UserRead

router = APIRouter(prefix="/users", tags=["users"])
Params = Annotated[ListParams, Depends()]
Reader = Annotated[Principal, Depends(require(Permission.MEMBERS_READ))]

@router.get("/me", response_model=UserRead)
def me(user: CurrentUser):
    return user

@router.get("")
def list_users(admin: Reader, db: DB, params: Params) -> Page[UserRead]:
    tenant = admin.tenant_id if get_settings().multi_tenant else None
    return params.page(*repository.page(db, tenant, params))
