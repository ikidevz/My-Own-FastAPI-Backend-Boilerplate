from conftest import CREDS
from helpers import main
from sqlalchemy.orm import Session
from test_account import start

from app.features.events import relay, webhooks
from app.features.events.models import Delivery


def admin(client, outbox):
    token = start(client, outbox)["access_token"]
    main([CREDS["email"], "acme", "--role", "admin"])
    return {"Authorization": f"Bearer {token}", "X-Tenant-Id": "acme"}

def rows(client):
    with Session(client.app.state.engine) as db:
        return db.query(Delivery).order_by(Delivery.id).all()

def test_tenant_isolation_and_idempotency(client, outbox, monkeypatch):
    monkeypatch.setattr(webhooks, "check_url", lambda url: None)
    headers = admin(client, outbox)
    other = {**headers, "X-Tenant-Id": "other"}
    assert client.get("/api/v1/users", headers=other).status_code == 403
    once = {**headers, "Idempotency-Key": "k1"}
    body = {"url": "https://example.com/hook"}
    first = client.post("/api/v1/webhooks", json=body, headers=once)
    assert first.status_code == 201 and "x-no-replay" not in first.headers
    again = client.post("/api/v1/webhooks", json=body, headers=once)
    assert again.status_code == 409 and first.json()["secret"] not in again.text
    stored = [client.app.state.redis.get(k) for k in client.app.state.redis.keys("idem:*")]
    assert first.json()["secret"].encode() not in b"".join(stored)
    changed = client.post("/api/v1/webhooks", json={"url": "https://example.com/x"}, headers=once)
    assert changed.status_code == 422

def test_outbox_retries_then_dead_letters(client, outbox, monkeypatch):
    monkeypatch.setattr(webhooks, "check_url", lambda url: None)
    headers = admin(client, outbox)
    client.post("/api/v1/webhooks", json={"url": "https://example.com/h"}, headers=headers)

    def fail(*args):
        raise OSError("down")

    monkeypatch.setattr(webhooks, "post", fail)
    clock = [2_000_000_000]
    monkeypatch.setattr(relay.time, "time", lambda: clock[0])
    for _ in range(6):
        relay.run_once(client.app.state.engine)
        clock[0] += 10_000
    hook, mail = rows(client)
    assert (hook.status, hook.attempts) == ("dead", 5)
    assert mail.status == "done"

def test_private_addresses_are_refused(client, outbox):
    headers = admin(client, outbox)
    for url in ["http://example.com", "https://127.0.0.1/x", "https://169.254.169.254/"]:
        r = client.post("/api/v1/webhooks", json={"url": url}, headers=headers)
        assert r.status_code == 422
