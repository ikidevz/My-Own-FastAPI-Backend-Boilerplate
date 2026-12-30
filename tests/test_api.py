import json
import subprocess
import sys
import time
from datetime import UTC, datetime

from conftest import CREDS
from fastapi import FastAPI
from fastapi.testclient import TestClient
from test_events import admin

from app.core.config import get_settings
from app.core.deprecation import deprecated
from app.core.timeout import Timeout
from app.features.events import service
from app.main import create_app


def test_lists_page_sort_and_search(client, outbox):
    headers = admin(client, outbox)
    for name in ["beta", "alpha_1", "alphax1"]:
        body = {"name": name, "permissions": ["members:read"]}
        assert client.post("/api/v1/api-keys", json=body, headers=headers).status_code == 201
    get = lambda q: client.get(f"/api/v1/api-keys?{q}", headers=headers)
    page = get("sort=-name&limit=2").json()
    assert page["total"] == 3 and [k["name"] for k in page["items"]] == ["beta", "alphax1"]
    assert [k["name"] for k in get("q=ALPHA_").json()["items"]] == ["alpha_1"]  # "_" is literal
    assert get("revoked=true").json()["total"] == 0
    assert get("sort=digest").status_code == 422

def test_every_error_has_one_shape(client):
    calls = [client.get("/api/v1/users/me"), client.get("/nope"), client.put("/health"),
             client.post("/api/v1/auth/login", json={}), client.post("/health", content=b"x" * 1_000_001)]
    assert [r.status_code for r in calls] == [401, 404, 405, 422, 413]
    assert all(set(r.json()["error"]) == {"code", "message", "request_id"} for r in calls)

def test_slow_requests_get_504_and_headers_mark_deprecation():
    app = FastAPI()
    app.add_middleware(Timeout, seconds=0.2)
    day = datetime(2027, 1, 1, tzinfo=UTC)
    def health() -> dict:
        return {}

    app.get("/slow")(lambda: time.sleep(1))
    app.get("/old", dependencies=[deprecated(day, day)])(health)
    with TestClient(app) as c:
        start = time.monotonic()
        assert c.get("/slow").status_code == 504
        assert time.monotonic() - start < 0.9
        assert c.get("/old").headers["sunset"] == "Fri, 01 Jan 2027 00:00:00 GMT"

def test_openapi_prints_to_stdout(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "t" * 32)
    monkeypatch.setenv("WEBHOOK_KEY", "h" * 32)
    get_settings.cache_clear()
    out = subprocess.run([sys.executable, "-m", "app.openapi"], capture_output=True, check=True, text=True)
    assert "/api/v1/api-keys" in json.loads(out.stdout)["paths"] and CREDS["password"] not in out.stdout

def test_timed_out_request_can_be_retried_safely(client, outbox, monkeypatch):
    headers = {**admin(client, outbox), "Idempotency-Key": "slow"}
    original, calls = service.ping, []

    def slow_ping(*args):
        calls.append(1)
        time.sleep(1.5)
        original(*args)

    monkeypatch.setattr(service, "ping", slow_ping)
    monkeypatch.setattr(get_settings(), "request_timeout_seconds", 0.5)
    with TestClient(create_app()) as slow:
        send = lambda: slow.post("/api/v1/webhooks/ping", headers=headers).status_code
        assert send() == 504
        assert send() == 409  # still running: not started twice
        time.sleep(1.5)
        assert send() == 202
    assert len(calls) == 1
