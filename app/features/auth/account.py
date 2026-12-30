import time

from fastapi import BackgroundTasks
from sqlalchemy.orm import Session

from app.core import mail, security
from app.core.errors import AppError
from app.features.apikeys import repository as keys
from app.features.auth import audit
from app.features.auth import repository as tokens
from app.features.users import repository as users
from app.features.users.models import User

TTL = {"verify": 86_400, "reset": 1_800}

def send_token(db: Session, user: User, purpose: str, tasks: BackgroundTasks) -> None:
    token = security.new_refresh_token()
    expires = int(time.time()) + TTL[purpose]
    tokens.add_email_token(db, security.digest(token), user.id, purpose, expires)
    db.commit()
    tasks.add_task(mail.send_logged, user.email, f"{purpose.title()} your account", f"Token: {token}")

def request(db: Session, email: str, purpose: str, tasks: BackgroundTasks) -> None:
    if user := users.by_email(db, email.lower()):
        send_token(db, user, purpose, tasks)

def _consume(db: Session, token: str, purpose: str) -> User:
    user_id = tokens.consume_email_token(db, security.digest(token), purpose)
    user = users.get(db, user_id) if user_id else None
    if not user:
        raise AppError(400, "invalid_token", "Invalid or expired token")
    return user

def verify_email(db: Session, token: str) -> None:
    user = _consume(db, token, "verify")
    user.verified = True
    audit.record(db, "email_verified", user.id)
    db.commit()

def _set_password(db: Session, user: User, password: str, action: str) -> None:
    user.password_hash = security.hash_password(password)
    user.token_version += 1  # kills outstanding access tokens
    user.failed_logins = user.locked_until = 0
    tokens.revoke_all(db, user.id)
    keys.revoke_all(db, user.id)
    tokens.expire_email_tokens(db, user.id, "reset")
    audit.record(db, action, user.id)
    db.commit()

def reset_password(db: Session, token: str, password: str) -> None:
    user = _consume(db, token, "reset")
    user.verified = True  # the token proves control of the mailbox
    _set_password(db, user, password, "password_reset")

def change_password(db: Session, user: User, current: str, new: str) -> None:
    if not security.verify_password(user.password_hash, current):
        raise AppError(400, "invalid_password", "Current password is wrong")
    _set_password(db, user, new, "password_changed")
