from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from conftest import CREDS
from helpers import main
from sqlalchemy import event
from sqlalchemy.exc import OperationalError
from test_events import admin

from app.db.session import Base
from app.features.users import repository


def test_migrations_match_models(client):
    with client.app.state.engine.connect() as conn:
        assert compare_metadata(MigrationContext.configure(conn), Base.metadata) == []

def test_member_list_has_no_n_plus_one(client, outbox):
    headers, seen = admin(client, outbox), []
    event.listen(client.app.state.engine, "before_cursor_execute", lambda *a: seen.append(1))
    client.get("/api/v1/users", headers=headers)
    one = len(seen)
    for name in ["b", "c"]:
        client.post("/api/v1/auth/register", json={**CREDS, "email": f"{name}@example.com"})
        main([f"{name}@example.com", "acme"])
    seen.clear()
    assert client.get("/api/v1/users", headers=headers).json()["total"] == 3
    assert len(seen) == one

def test_outage_is_a_safe_503(client, monkeypatch):
    def down(*args):
        raise OperationalError("SELECT secret", {}, Exception("host=db.internal"))

    monkeypatch.setattr(repository, "by_email", down)
    r = client.post("/api/v1/auth/login", json=CREDS)
    assert r.status_code == 503 and "internal" not in r.text and "SELECT" not in r.text
