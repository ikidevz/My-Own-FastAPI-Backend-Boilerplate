import json
import logging
import time

from conftest import CREDS
from fastapi import BackgroundTasks, FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.logging import JsonFormatter
from app.core.timeout import Timeout


def test_background_work_does_not_count_against_the_timeout():
    app, ran = FastAPI(), []
    app.add_middleware(Timeout, seconds=0.3)

    def slow() -> None:
        time.sleep(0.6)
        ran.append(1)

    @app.get("/x")
    def x(tasks: BackgroundTasks) -> None:
        tasks.add_task(slow)

    with TestClient(app) as c:
        assert c.get("/x").status_code == 200
    assert ran == [1]

def test_password_reset_proves_the_mailbox(client, outbox):
    client.post("/api/v1/auth/register", json=CREDS)
    client.post("/api/v1/auth/password/forgot", json={"email": CREDS["email"]})
    new = "a-different-long-password"
    body = {"token": outbox[-1], "password": new}
    assert client.post("/api/v1/auth/password/reset", json=body).status_code == 204
    assert client.post("/api/v1/auth/login", json={**CREDS, "password": new}).status_code == 200

def test_redaction_keeps_logs_valid_json():
    record = logging.LogRecord("x", logging.INFO, "", 0, 'token=abc\\" and password=p\\q\n', (), None)
    assert "abc" not in json.loads(JsonFormatter().format(record))["message"]

def test_env_example_loads():
    Settings(_env_file=".env.example", jwt_secret="t" * 32, webhook_key="h" * 32)
