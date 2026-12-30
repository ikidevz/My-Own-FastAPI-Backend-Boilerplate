import logging
import time

from sqlalchemy.orm import Session

from app.core import security
from app.core.config import get_settings
from app.core.errors import AppError
from app.features.auth import audit, mfa
from app.features.auth import repository as tokens
from app.features.auth.schemas import Credentials, Tokens
from app.features.users import repository
from app.features.users.models import User

log = logging.getLogger("auth")

def register(db: Session, data: Credentials) -> User:
    user = repository.add(db, data.email.lower(), security.hash_password(data.password))
    if not user:
        raise AppError(409, "conflict", "Account cannot be created")
    audit.record(db, "registered", user.id)  # same transaction as the user
    db.commit()
    return user

def _issue(db: Session, user_id: int) -> Tokens:
    token = security.new_refresh_token()
    expires = int(time.time()) + get_settings().refresh_ttl
    tokens.add_refresh(db, security.digest(token), user_id, expires)
    version = repository.get(db, user_id).token_version
    db.commit()
    return Tokens(access_token=security.create_access_token(user_id, version), refresh_token=token)

def _count_failure(db: Session, user: User) -> None:
    s = get_settings()
    if repository.count_failure(db, user.id) >= s.max_failed_logins:
        user.failed_logins, user.locked_until = 0, int(time.time()) + s.lockout_seconds
        audit.record(db, "account_locked", user.id)
    audit.record(db, "login_failed", user.id)
    db.commit()

def login(db: Session, data: Credentials) -> Tokens:
    user = repository.by_email(db, data.email.lower())
    hashed = user.password_hash if user else security.DUMMY_HASH
    valid = security.verify_password(hashed, data.password)
    locked = bool(user) and user.locked_until > time.time()
    if not user or locked or not valid:
        if user and not locked:
            _count_failure(db, user)
        log.warning("login failed")
        raise AppError(401, "invalid_credentials", "Invalid email or password")
    if get_settings().require_verified_email and not user.verified:
        raise AppError(403, "email_not_verified", "Verify your email first")
    mfa.check(db, user, getattr(data, "otp", None))
    user.failed_logins = 0
    audit.record(db, "login", user.id)
    return _issue(db, user.id)

def refresh(db: Session, token: str) -> Tokens:
    row = tokens.get_refresh(db, security.digest(token))
    if not row or row.expires_at < time.time():
        raise AppError(401, "invalid_token", "Invalid refresh token")
    if not tokens.revoke_one(db, row.digest):
        # A used token came back: assume theft and end every session.
        tokens.revoke_all(db, row.user_id)
        audit.record(db, "refresh_reuse", row.user_id)
        db.commit()
        log.warning("refresh reuse user_id=%s", row.user_id)
        raise AppError(401, "invalid_token", "Invalid refresh token")
    return _issue(db, row.user_id)

def logout(db: Session, token: str) -> None:
    if user_id := tokens.delete_refresh(db, security.digest(token)):
        audit.record(db, "logout", user_id)
    db.commit()

def revoke_session(db: Session, user: User, session_id: str) -> None:
    if not tokens.delete_refresh(db, session_id, user.id):
        raise AppError(404, "not_found", "No such session")
    audit.record(db, "session_revoked", user.id)
    db.commit()

def logout_all(db: Session, user: User) -> None:
    user.token_version += 1  # access tokens die now, not at expiry
    tokens.revoke_all(db, user.id)
    audit.record(db, "logout_all", user.id)
    db.commit()
