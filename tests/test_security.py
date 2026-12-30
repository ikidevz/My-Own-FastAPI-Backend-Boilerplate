import json
import logging
import socket
import time

import httpx
import jwt
from conftest import CREDS
from test_account import start
from test_events import admin

from app.core.logging import JsonFormatter
from app.features.events import webhooks

A = "/api/v1/auth"

def bearer(token):
    return {"Authorization": f"Bearer {token}"}

def test_injection_is_just_data(client, outbox):
    headers = admin(client, outbox)
    evil = "x' OR '1'='1"
    assert client.post(f"{A}/login", json={**CREDS, "password": evil + "-padding"}).status_code == 401
    assert client.get("/api/v1/users", headers={**headers, "X-Tenant-Id": evil}).status_code == 403
    r = client.get("/health")
    assert r.headers["content-security-policy"].startswith("default-src 'none'")

def test_forged_tokens_are_refused(client, outbox):
    token = start(client, outbox)["access_token"]
    claims = jwt.decode(token, options={"verify_signature": False})
    forged = [jwt.encode(claims, "w" * 32), jwt.encode(claims, None, algorithm="none"),
              jwt.encode({**claims, "exp": int(time.time()) - 1}, "t" * 32),
              jwt.encode({**claims, "aud": "other"}, "t" * 32), token[:-4] + "AAAA"]
    for bad in forged:
        assert client.get("/api/v1/users/me", headers=bearer(bad)).status_code == 401

def test_sessions_belong_to_their_owner(client, outbox):
    mine = start(client, outbox)
    second = client.post(f"{A}/login", json=CREDS).json()
    other = {**CREDS, "email": "eve@example.com"}
    client.post(f"{A}/register", json=other)
    client.post(f"{A}/verify", json={"token": outbox[-1]})
    eve = client.post(f"{A}/login", json=other).json()["access_token"]
    ids = [s["id"] for s in client.get(f"{A}/sessions", headers=bearer(mine["access_token"])).json()]
    assert len(ids) == 2
    assert client.delete(f"{A}/sessions/{ids[0]}", headers=bearer(eve)).status_code == 404
    client.post(f"{A}/logout", json={"refresh_token": mine["refresh_token"]})
    # A logged-out token coming back must not end the other session.
    client.post(f"{A}/refresh", json={"refresh_token": mine["refresh_token"]})
    live = client.post(f"{A}/refresh", json={"refresh_token": second["refresh_token"]})
    assert live.status_code == 200
    access = bearer(live.json()["access_token"])
    assert client.post(f"{A}/logout-all", headers=access).status_code == 204
    assert client.get("/api/v1/users/me", headers=access).status_code == 401

def test_ids_and_audit_stay_in_their_tenant(client, outbox):
    headers = admin(client, outbox)
    key = client.post("/api/v1/api-keys", json={"name": "k", "permissions": ["members:read"]}, headers=headers)
    from helpers import main
    main([CREDS["email"], "other", "--role", "admin"])
    there = {**headers, "X-Tenant-Id": "other"}
    assert client.delete(f"/api/v1/api-keys/{key.json()['id']}", headers=there).status_code == 404
    seen = [e["action"] for e in client.get("/api/v1/audit", headers=there).json()["items"]]
    assert seen == ["role_admin"]

def test_api_rate_limit(client, monkeypatch):
    monkeypatch.setenv("RATE_LIMIT", "1")
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "rate_limit", 1)
    client.get("/api/v1/users/me")
    assert client.get("/api/v1/users/me").status_code == 429

def test_webhook_signature_and_pinned_address(monkeypatch):
    stamp = str(int(time.time()))
    good = webhooks.sign("s", stamp, b"{}")
    assert webhooks.verify("s", stamp, good, b"{}")
    assert not webhooks.verify("s", stamp, good, b"{ }")
    assert not webhooks.verify("s", "1", webhooks.sign("s", "1", b"{}"), b"{}")
    sent, lookups = [], []

    def resolve(*args):
        lookups.append(args)
        return [(0, 0, 0, "", ("93.184.216.34", 443))]

    def fake_post(self, url, **kw):
        sent.append((url, kw))
        return httpx.Response(200, request=httpx.Request("POST", url))

    monkeypatch.setattr(socket, "getaddrinfo", resolve)
    monkeypatch.setattr(httpx.Client, "post", fake_post)
    webhooks.post("https://hooks.example.com/x", "s", b"{}")
    url, kw = sent[0]
    assert url == "https://93.184.216.34/x" and len(lookups) == 1
    assert kw["headers"]["Host"] == kw["extensions"]["sni_hostname"] == "hooks.example.com"

def test_secrets_are_redacted_from_logs():
    record = logging.LogRecord("x", logging.INFO, "", 0, "Bearer abc.def bk_123 password=hunter2", (), None)
    line = json.loads(JsonFormatter().format(record))["message"]
    assert not any(s in line for s in ("abc.def", "bk_123", "hunter2"))
