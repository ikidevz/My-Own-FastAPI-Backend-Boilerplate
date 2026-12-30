from fastapi import APIRouter, BackgroundTasks, Depends
from pydantic import BaseModel

from app.core.ratelimit import rate_limit
from app.db.session import DB
from app.features.auth import account, repository, service
from app.features.auth.dependencies import CurrentUser
from app.features.auth.schemas import (
    ChangeRequest,
    Credentials,
    EmailRequest,
    LoginRequest,
    RefreshRequest,
    ResetRequest,
    TokenRequest,
    Tokens,
)
from app.features.users.schemas import UserRead

router = APIRouter(prefix="/auth", tags=["auth"], dependencies=[Depends(rate_limit)])

@router.post("/register", response_model=UserRead, status_code=201)
def register(data: Credentials, db: DB, tasks: BackgroundTasks):
    user = service.register(db, data)
    account.send_token(db, user, "verify", tasks)
    return user

@router.post("/login", response_model=Tokens)
def login(data: LoginRequest, db: DB):
    return service.login(db, data)

@router.post("/refresh", response_model=Tokens)
def refresh(data: RefreshRequest, db: DB):
    return service.refresh(db, data.refresh_token)

@router.post("/logout", status_code=204)
def logout(data: RefreshRequest, db: DB) -> None:
    service.logout(db, data.refresh_token)

@router.post("/verify/request", status_code=202)
def request_verify(data: EmailRequest, db: DB, tasks: BackgroundTasks) -> None:
    account.request(db, data.email, "verify", tasks)

@router.post("/verify", status_code=204)
def verify(data: TokenRequest, db: DB) -> None:
    account.verify_email(db, data.token)

@router.post("/password/forgot", status_code=202)
def forgot(data: EmailRequest, db: DB, tasks: BackgroundTasks) -> None:
    account.request(db, data.email, "reset", tasks)

@router.post("/password/reset", status_code=204)
def reset(data: ResetRequest, db: DB) -> None:
    account.reset_password(db, data.token, data.password)

@router.post("/password/change", status_code=204)
def change(data: ChangeRequest, user: CurrentUser, db: DB) -> None:
    account.change_password(db, user, data.current_password, data.new_password)

class SessionRead(BaseModel):
    id: str
    expires_at: int

@router.get("/sessions")
def sessions(user: CurrentUser, db: DB) -> list[SessionRead]:
    return [{"id": t.digest, "expires_at": t.expires_at} for t in repository.sessions(db, user.id)]

@router.delete("/sessions/{session_id}", status_code=204)
def revoke_session(session_id: str, user: CurrentUser, db: DB) -> None:
    service.revoke_session(db, user, session_id)

@router.post("/logout-all", status_code=204)
def logout_all(user: CurrentUser, db: DB) -> None:
    service.logout_all(db, user)
