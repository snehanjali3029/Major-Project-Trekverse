import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"   # isolated DB: never touches real data
os.environ["SECRET_KEY"] = "test-secret"

import pytest
from fastapi.testclient import TestClient

from backend import config
config.ARTIFACT_DIR = Path(_tmp) / "artifacts"
from backend.services import ml_service  # noqa: E402
ml_service.ARTIFACT_DIR = config.ARTIFACT_DIR
from backend.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


def _login(client, u, p):
    r = client.post("/api/auth/login", json={"username": u, "password": p})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


@pytest.fixture(scope="session")
def admin(client): return _login(client, "admin", "Admin@123")
@pytest.fixture(scope="session")
def faculty(client): return _login(client, "faculty", "Faculty@123")      # CS501, CS502
@pytest.fixture(scope="session")
def faculty3(client): return _login(client, "faculty3", "Faculty@123")    # ECE only
@pytest.fixture(scope="session")
def student(client): return _login(client, "S001", "Student@123")
