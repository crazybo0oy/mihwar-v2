"""Test fixtures. Tests run against a real PostgreSQL database (never the dev/prod one).

Set MIHWAR_TEST_DATABASE_URL, e.g.
  postgresql+psycopg://mihwar:pass@localhost:5432/mihwar_test
The schema is rebuilt with Alembic at session start and every table is truncated per test.
"""
import os
import tempfile

import pytest

TEST_DB = os.environ.get("MIHWAR_TEST_DATABASE_URL")
if not TEST_DB:
    raise RuntimeError("MIHWAR_TEST_DATABASE_URL is required to run the tests")
if not any(x in TEST_DB.rsplit("/", 1)[-1] for x in ("test",)):
    raise RuntimeError("Refusing to run tests against a database whose name does not contain 'test'")

os.environ.update({
    "MIHWAR_DATABASE_URL": TEST_DB,
    "MIHWAR_SECRET_KEY": "test-secret-key-for-automated-tests-only-0123456789",
    "MIHWAR_ENVIRONMENT": "test",
    "MIHWAR_INITIAL_ADMIN_USERNAME": "admin",
    "MIHWAR_INITIAL_ADMIN_PASSWORD": "Initial-Pass-2026",
    "MIHWAR_LOGIN_MAX_FAILURES": "5",
    "MIHWAR_LOGIN_IP_MAX_FAILURES": "1000",
    "MIHWAR_STORAGE_DIR": tempfile.mkdtemp(prefix="mihwar-test-storage-"),
    "MIHWAR_UPLOAD_MAX_MB": "1",
})

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.core.database import get_engine, get_session_factory  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base  # noqa: E402
from app.services.bootstrap import bootstrap  # noqa: E402

ADMIN_PW = "Initial-Pass-2026"
NEW_ADMIN_PW = "Changed-Pass-2026"
BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture(scope="session", autouse=True)
def schema():
    cfg = Config(os.path.join(BACKEND_DIR, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(BACKEND_DIR, "migrations"))
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    yield


@pytest.fixture(autouse=True)
def clean_db(schema):
    tables = ", ".join(sorted(Base.metadata.tables))
    with get_engine().begin() as conn:
        conn.execute(text(f"TRUNCATE {tables} CASCADE"))
    db = get_session_factory()()
    bootstrap(db)
    db.close()
    yield


@pytest.fixture
def db():
    s = get_session_factory()()
    yield s
    s.close()


class ApiClient(TestClient):
    """TestClient that remembers the CSRF token after login."""

    csrf: str | None = None

    def request(self, method, url, *args, **kwargs):
        headers = dict(kwargs.pop("headers", None) or {})
        if self.csrf and method.upper() not in ("GET", "HEAD", "OPTIONS") and "X-CSRF-Token" not in headers:
            headers["X-CSRF-Token"] = self.csrf
        return super().request(method, url, *args, headers=headers, **kwargs)

    def login(self, username: str, password: str, expect: int = 200):
        r = self.post("/api/auth/login", json={"username": username, "password": password})
        assert r.status_code == expect, r.text
        if r.status_code == 200:
            self.csrf = r.json()["csrf_token"]
        return r


@pytest.fixture
def client():
    with ApiClient(app) as c:
        yield c


@pytest.fixture
def new_client():
    clients = []

    def make():
        c = ApiClient(app)
        clients.append(c)
        return c

    yield make
    for c in clients:
        c.close()


@pytest.fixture
def admin(new_client):
    """Logged-in initial administrator who has already changed the temporary password."""
    c = new_client()
    c.login("admin", ADMIN_PW)
    r = c.post("/api/auth/change-password", json={"current_password": ADMIN_PW, "new_password": NEW_ADMIN_PW})
    assert r.status_code == 200, r.text
    return c


@pytest.fixture
def make_user(admin, new_client):
    """Create a user with the given roles and return a logged-in client for them."""

    def _make(username: str, roles: list[str], password: str = "User-Pass-2026", login: bool = True):
        r = admin.post("/api/users", json={
            "username": username, "full_name": f"مستخدم {username}", "password": password,
            "role_codes": roles, "must_change_password": False,
        })
        assert r.status_code == 201, r.text
        if not login:
            return r.json()
        c = new_client()
        c.login(username, password)
        c.user = r.json()
        return c

    return _make
