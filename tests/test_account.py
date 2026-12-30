import json
import logging

from alembic import command
from alembic.config import Config
from conftest import CREDS
from helpers import main
from test_auth import verify

from app.core.config import get_settings
from app.core.logging import JsonFormatter

A = "/api/v1/auth"

def start(client, outbox):
    client.post(f"{A}/register", json=CREDS)
    verify(client, outbox)
    return client.post(f"{A}/login", json=CREDS).json()

def test_reset_kills_sessions_and_token_is_single_use(client, outbox):
    old = start(client, outbox)
    assert client.post(f"{A}/password/forgot", json={"email": CREDS["email"]}).status_code == 202
    body = {"token": outbox[-1], "password": "another-long-password"}
    assert client.post(f"{A}/password/reset", json=body).status_code == 204
    assert client.post(f"{A}/password/reset", json=body).status_code == 400
    auth = {"Authorization": f"Bearer {old['access_token']}"}
    assert client.get("/api/v1/users/me", headers=auth).status_code == 401
    assert client.post(f"{A}/refresh", json={"refresh_token": old["refresh_token"]}).status_code == 401

def test_change_logout_and_admin(client, outbox):
    old = start(client, outbox)
    assert client.post(f"{A}/logout", json={"refresh_token": old["refresh_token"]}).status_code == 204
    assert client.post(f"{A}/refresh", json={"refresh_token": old["refresh_token"]}).status_code == 401
    auth = {"Authorization": f"Bearer {old['access_token']}"}
    assert main([CREDS["email"], "acme", "--role", "admin"]) == 0
    assert client.get("/api/v1/users", headers={**auth, "X-Tenant-Id": "acme"}).json()["total"] == 1
    change = {"current_password": CREDS["password"], "new_password": "another-long-password"}
    assert client.post(f"{A}/password/change", json=change, headers=auth).status_code == 204
    assert client.get("/api/v1/users/me", headers=auth).status_code == 401

def test_lockout(client, outbox):
    start(client, outbox)
    for _ in range(5):
        client.post(f"{A}/login", json={**CREDS, "password": "wrong-password-here"})
    assert client.post(f"{A}/login", json=CREDS).status_code == 401

def test_rate_limit(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "auth_rate_limit", 1)
    client.post(f"{A}/login", json=CREDS)
    assert client.post(f"{A}/login", json=CREDS).status_code == 429

def test_http_guards(client):
    assert client.post(f"{A}/login", content=b"x" * 1_000_001).status_code == 413
    r = client.get("/health", headers={"Origin": "https://ok.example"})
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["access-control-allow-origin"] == "https://ok.example"
    bad = client.get("/health", headers={"Origin": "https://bad.example"})
    assert "access-control-allow-origin" not in bad.headers
    assert client.get("/docs").status_code == 404

def test_json_logs():
    record = logging.LogRecord("x", logging.INFO, "", 0, "hi", (), None)
    assert json.loads(JsonFormatter().format(record))["message"] == "hi"

def test_migrations_reverse(client):
    command.downgrade(Config("alembic.ini"), "base")
    command.upgrade(Config("alembic.ini"), "head")
