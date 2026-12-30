"""Opening for multi-factor authentication: not implemented. See EXTENDING.md."""
from sqlalchemy.orm import Session

from app.features.users.models import User


def check(db: Session, user: User, code: str | None) -> None:
    """Called after the password is verified. Raise AppError to refuse the login."""
