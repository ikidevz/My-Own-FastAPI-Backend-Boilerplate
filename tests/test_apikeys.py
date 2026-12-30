import time

from conftest import CREDS
from helpers import main
from sqlalchemy.orm import Session
from test_events import admin, rows

from app.features.apikeys.models import ApiKey
from app.features.auth.models import AuditEvent
from app.features.events import relay
from app.features.retention import service

URL = "/api/v1/api-keys"
BODY = {"name": "ci", "permissions": ["members:read"]}

def make(client, outbox):
    headers = admin(client, outbox)
    made = client.post(URL, json=BODY, headers=headers)
    assert made.status_code == 201
    return headers, made.json()["id"], {"X-API-Key": made.json()["key"]}

def test_key_is_limited_hashed_and_revocable(client, outbox):
    headers, key_id, key = make(client, outbox)
    assert client.get("/api/v1/users", headers=key).status_code == 200
    assert client.post("/api/v1/webhooks/ping", headers=key).status_code == 403
    assert client.post(URL, json=BODY, headers=key).status_code == 403
    assert client.get("/api/v1/users", headers={**key, "X-Tenant-Id": "other"}).status_code == 403
    with Session(client.app.state.engine) as db:
        assert db.get(ApiKey, key_id).digest != key["X-API-Key"]
    assert key["X-API-Key"] not in client.get(URL, headers=headers).text
    assert client.delete(f"{URL}/{key_id}", headers=headers).status_code == 204
    assert client.get("/api/v1/users", headers=key).status_code == 401

def test_key_follows_its_creator(client, outbox):
    _, _, key = make(client, outbox)
    main([CREDS["email"], "acme", "--role", "user"])
    assert client.get("/api/v1/users", headers=key).status_code == 403
    main([CREDS["email"], "acme", "--remove"])
    main([CREDS["email"], "acme", "--role", "admin"])
    assert client.get("/api/v1/users", headers=key).status_code == 401

def test_purge_removes_only_old_records(client, outbox, monkeypatch):
    make(client, outbox)
    relay.run_once(client.app.state.engine)
    with Session(client.app.state.engine) as db:
        service.purge(db)
        assert db.query(AuditEvent).count() and db.query(ApiKey).count()
        later = time.time() + 400 * 86_400
        monkeypatch.setattr(service.time, "time", lambda: later)
        service.purge(db)
        assert not db.query(AuditEvent).count() and not db.query(ApiKey).count()
    assert not rows(client)
