import pytest
from conftest import CREDS
from helpers import main
from test_account import start
from test_events import admin

from app.core import mail
from app.core.config import get_settings

ROUTES = [("GET", "/api/v1/users"), ("POST", "/api/v1/webhooks/ping"), ("POST", "/api/v1/webhooks")]

def test_plain_member_is_denied_everywhere(client, outbox):
    headers = admin(client, outbox)
    main([CREDS["email"], "acme", "--role", "user"])
    for method, path in ROUTES:
        r = client.request(method, path, headers=headers, json={"url": "https://example.com"})
        assert r.status_code == 403, path

def test_no_replay_after_access_is_removed(client, outbox):
    headers = {**admin(client, outbox), "Idempotency-Key": "k"}
    for _ in range(2):
        assert client.post("/api/v1/webhooks/ping", headers=headers).status_code == 202
    assert main([CREDS["email"], "acme", "--remove"]) == 0
    assert client.post("/api/v1/webhooks/ping", headers=headers).status_code == 403

def test_unconfigured_mail_is_a_failure(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "t" * 32)
    monkeypatch.setenv("WEBHOOK_KEY", "h" * 32)
    monkeypatch.setenv("MAIL_COMMAND", "")
    monkeypatch.setenv("DEBUG", "false")
    get_settings.cache_clear()
    with pytest.raises(RuntimeError):
        mail.send("a@example.com", "s", "b")
    mail.send_logged("a@example.com", "s", "b")  # logs, does not raise

def test_tenancy_can_be_switched_off(client, outbox, monkeypatch):
    monkeypatch.setattr(get_settings(), "multi_tenant", False)
    headers = {"Authorization": f"Bearer {start(client, outbox)['access_token']}"}
    assert client.get("/api/v1/users", headers=headers).status_code == 403  # RBAC still applies
    assert main([CREDS["email"], "--role", "admin"]) == 0
    assert client.get("/api/v1/users", headers=headers).json()["total"] == 1
    assert client.post("/api/v1/webhooks/ping", headers=headers).status_code == 202
