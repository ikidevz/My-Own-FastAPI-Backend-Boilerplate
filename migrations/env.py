from alembic import context

from app.core.config import get_settings
from app.db.session import Base, make_engine
from app.features.apikeys import models as _keys  # noqa: F401
from app.features.auth import models as _auth  # noqa: F401
from app.features.events import models as _events  # noqa: F401
from app.features.tenants import models as _tenants  # noqa: F401
from app.features.users import models as _users  # noqa: F401

with make_engine(get_settings().database_url).connect() as conn:
    context.configure(connection=conn, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
