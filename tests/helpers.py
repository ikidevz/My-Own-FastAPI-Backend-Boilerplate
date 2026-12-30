"""Sets up roles through the same services the API uses."""
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import make_engine
from app.features.tenants import service
from app.features.tenants.roles import DEFAULT_TENANT
from app.features.users import repository as users


def main(argv: list[str]) -> int:
    """[email, tenant?, "--role", name] or [email, tenant?, "--remove"]"""
    email, *rest = argv
    tenant = rest.pop(0) if rest and not rest[0].startswith("--") else DEFAULT_TENANT
    engine = make_engine(get_settings().database_url)
    with Session(engine) as db:
        user = users.by_email(db, email)
        if rest == ["--remove"]:
            service.remove_member(db, tenant, user)
        else:
            service.set_role(db, tenant, user, rest[1] if rest else "user")
    engine.dispose()
    return 0
