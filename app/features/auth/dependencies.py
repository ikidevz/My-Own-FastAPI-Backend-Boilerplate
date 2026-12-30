from typing import Annotated

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core import security
from app.core.errors import AppError
from app.db.session import DB
from app.features.users import repository
from app.features.users.models import User

bearer = HTTPBearer(auto_error=False)

def current_user(db: DB, cred: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]) -> User:
    try:
        uid, version = security.read_access_token(cred.credentials) if cred else (0, 0)
        user = repository.get(db, uid)
        if user and user.token_version != version:
            user = None
    except (jwt.InvalidTokenError, ValueError):
        user = None
    if not user:
        raise AppError(401, "unauthorized", "Authentication required")
    return user

CurrentUser = Annotated[User, Depends(current_user)]
