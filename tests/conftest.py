import os

import fakeredis
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from app.core import mail, store
from app.core.config import get_settings
from app.main import create_app

CREDS = {"email": "ada@example.com", "password": "correct-horse-battery"}

@pytest.fixture
def outbox(monkeypatch):
    sent: list[str] = []
    monkeypatch.setattr(mail, "send", lambda to, subject, body: sent.append(body.split()[-1]))
    return sent

@pytest.fixture
def client(tmp_path, monkeypatch, outbox):
    env = {"DATABASE_URL": os.getenv("TEST_DATABASE_URL") or f"sqlite:///{tmp_path}/t.db", "JWT_SECRET": "t" * 32, "WEBHOOK_KEY": "h" * 32, "DEBUG": "false",
           "AUTH_RATE_LIMIT": "100", "CORS_ORIGINS": '["https://ok.example"]'}
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    get_settings.cache_clear()
    fake = fakeredis.FakeRedis()
    monkeypatch.setattr(store, "connect", lambda url: fake)
    command.downgrade(Config("alembic.ini"), "base")  # TEST_DATABASE_URL is wiped
    command.upgrade(Config("alembic.ini"), "head")
    with TestClient(create_app()) as c:
        yield c
