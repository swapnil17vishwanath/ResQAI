import os
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient

from alembic import command

test_directory = TemporaryDirectory()
os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL", "sqlite:///" + Path(test_directory.name, "resqai.sqlite3").as_posix())
os.environ["RESQAI_DEMO"] = "1"
os.environ["PUBLIC_ORIGIN"] = "http://testserver"
os.environ["COOKIE_SECURE"] = "0"

from app.db import engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    config = Config("alembic.ini")
    command.upgrade(config, "head")
    command.check(config)
    try:
        with TestClient(app) as browser:
            yield browser
    finally:
        engine.dispose()
        test_directory.cleanup()


@pytest.fixture
def admin_client(client):
    response = client.post("/auth/login", json={"email": "operator@resqai.local", "password": "ResQAI-demo-2026"})
    assert response.status_code == 200
    return client
