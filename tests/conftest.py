"""Test configuration. Sets a throwaway SQLite DB BEFORE the app is imported."""

import os
import pathlib
import tempfile

TEST_DB = pathlib.Path(tempfile.gettempdir()) / "ytrace_test.db"
if TEST_DB.exists():
    TEST_DB.unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB}"
os.environ["SEED_DB"] = "true"
os.environ["SECRET_KEY"] = "test-secret-key"
os.environ["PIPELINE_MODE"] = "sync"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    # The context manager triggers lifespan: init_db() + seed_all().
    with TestClient(app) as c:
        yield c


def auth_headers(client: TestClient, email: str, password: str) -> dict:
    res = client.post("/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}
