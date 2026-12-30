import logging

from conftest import CREDS
from test_account import start

from app.core.config import get_settings

API = "/api/v1"
EVE = {**CREDS, "email": "eve@example.com"}

def headers(client, outbox, who):
    client.post(f"{API}/auth/register", json=who)
    client.post(f"{API}/auth/verify", json={"token": outbox[-1]})
    token = client.post(f"{API}/auth/login", json=who).json()["access_token"]
    return {"Authorization": f"Bearer {token}", "X-Tenant-Id": "acme"}

def test_roles_and_members_without_a_cli(client, outbox, monkeypatch):
    boss = {"Authorization": f"Bearer {start(client, outbox)['access_token']}", "X-Tenant-Id": "acme"}
    assert client.post(f"{API}/tenants", json={"id": "acme"}, headers=boss).status_code == 403
    monkeypatch.setattr(get_settings(), "admin_email", CREDS["email"])
    assert client.post(f"{API}/tenants", json={"id": "acme"}, headers=boss).status_code == 201
    eve = headers(client, outbox, EVE)

    def put(path, body, who):
        return client.put(f"{API}/{path}", json=body, headers=who).status_code

    assert put("roles/lead", {"permissions": ["members:read", "members:manage", "roles:manage"]}, boss) == 204
    assert put("members", {"email": EVE["email"], "role": "lead"}, boss) == 204
    assert client.get(f"{API}/users", headers=eve).status_code == 200
    # No escalation: not to admin, not over an admin, not through a new role.
    assert put("members", {"email": EVE["email"], "role": "admin"}, eve) == 403
    assert put("members", {"email": CREDS["email"], "role": "user"}, eve) == 403
    assert put("roles/x1", {"permissions": ["audit:read"]}, eve) == 403
    assert put("roles/admin", {"permissions": []}, boss) == 409
    assert put("members", {"email": CREDS["email"], "role": "user"}, boss) == 409  # last admin
    assert client.delete(f"{API}/roles/lead", headers=boss).status_code == 409
    eve_id = next(u["id"] for u in client.get(f"{API}/users", headers=boss).json()["items"] if u["email"] == EVE["email"])
    assert client.delete(f"{API}/members/{eve_id}", headers=boss).status_code == 204
    assert client.get(f"{API}/users", headers=eve).status_code == 403
    assert client.delete(f"{API}/roles/lead", headers=boss).status_code == 204

def test_monitoring(client, outbox, monkeypatch):
    assert client.get("/metrics").status_code == 404
    monkeypatch.setattr(get_settings(), "metrics_token", type(get_settings().jwt_secret)("m"))
    client.get("/ready")
    text = client.get("/metrics", headers={"Authorization": "Bearer m"}).text
    assert 'route="/ready",status="200"' in text and "deliveries_dead 0" in text

def test_request_id_reaches_the_audit_trail(client, outbox, monkeypatch):
    monkeypatch.setattr(get_settings(), "admin_email", CREDS["email"])
    boss = {"Authorization": f"Bearer {start(client, outbox)['access_token']}", "X-Tenant-Id": "acme"}
    rid = client.post(f"{API}/tenants", json={"id": "acme"}, headers=boss).headers["x-request-id"]
    assert client.get(f"{API}/audit", headers=boss).json()["items"][0]["request_id"] == rid

def test_errors_and_slow_queries_are_logged(client, monkeypatch):
    from sqlalchemy import text

    from app.db.session import make_engine

    seen: list[str] = []
    handler = logging.Handler()
    handler.emit = lambda record: seen.append(record.getMessage())
    logging.getLogger().addHandler(handler)
    monkeypatch.setattr(get_settings(), "db_slow_query_ms", 0)
    with make_engine("sqlite://").connect() as conn:
        conn.execute(text("SELECT 1"))
    monkeypatch.setattr(client.app.state.redis, "ping", lambda: 1 / 0)
    assert client.get("/ready").status_code == 500
    logging.getLogger().removeHandler(handler)
    assert any("slow query" in m for m in seen) and "unhandled error" in seen

def test_busy_server_sheds_load(client, outbox):
    from app.core.concurrency import ConcurrencyLimit

    client.get("/health")
    layer = client.app.middleware_stack
    while not isinstance(layer, ConcurrencyLimit):
        layer = layer.app
    layer.limit = 0
    assert client.get("/ready").status_code == 503
    assert client.get("/health").status_code == 200
