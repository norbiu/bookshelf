"""Test fixtures. API tests run against a real PostgreSQL database.

Set TEST_DATABASE_URL (default: postgresql+psycopg://bookshelf:bookshelf@localhost:55432/bookshelf_test).
The database is created if missing and migrated with Alembic once per test session.
"""

import os
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://bookshelf:bookshelf@localhost:55432/bookshelf_test",
)
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["SESSION_COOKIE_SECURE"] = "false"
os.environ.setdefault("TRUSTED_PROXIES", "")

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.auth import service as auth_service  # noqa: E402
from app.core.clock import get_clock, get_sleeper  # noqa: E402
from app.core.config import Settings, get_settings  # noqa: E402
from app.core.database import get_engine, new_session  # noqa: E402
from app.main import app  # noqa: E402

TABLES = [
    "book_authors",
    "loans",
    "books",
    "authors",
    "sessions",
    "login_attempts",
    "household_users",
]
USERNAME = "familia"
PASSWORD = "parola-sigura-123"


def _ensure_database() -> None:
    url = make_url(TEST_DATABASE_URL)
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": url.database}
        )
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{url.database}"'))
    admin.dispose()


@pytest.fixture(scope="session", autouse=True)
def migrated_database() -> Iterator[None]:
    _ensure_database()
    engine = get_engine()
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    config = Config(os.path.join(os.path.dirname(__file__), "..", "alembic.ini"))
    command.upgrade(config, "head")
    yield


@pytest.fixture(autouse=True)
def clean_tables() -> Iterator[None]:
    yield
    with get_engine().begin() as conn:
        conn.execute(text(f"TRUNCATE {', '.join(TABLES)} CASCADE"))


@pytest.fixture
def db() -> Iterator[Session]:
    session = new_session()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@dataclass
class FakeClock:
    now: datetime = field(default_factory=lambda: datetime(2026, 3, 1, 10, 0, tzinfo=UTC))
    sleeps: list[float] = field(default_factory=list)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **kwargs: float) -> None:
        self.now += timedelta(**kwargs)

    async def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += timedelta(seconds=seconds)


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def settings() -> Settings:
    return Settings()


@pytest.fixture
def client(clock: FakeClock, settings: Settings) -> Iterator[TestClient]:
    app.dependency_overrides[get_clock] = lambda: clock
    app.dependency_overrides[get_sleeper] = lambda: clock.sleep
    app.dependency_overrides[get_settings] = lambda: settings
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def user(db: Session, clock: FakeClock) -> str:
    auth_service.create_or_reset_user(db, USERNAME, PASSWORD, clock())
    return USERNAME


@pytest.fixture
def auth_client(client: TestClient, user: str) -> TestClient:
    """A logged-in client that sends the CSRF header on every request."""
    response = client.post("/api/auth/login", json={"username": user, "password": PASSWORD})
    assert response.status_code == 200, response.text
    client.headers["X-CSRF-Token"] = response.json()["csrf_token"]
    return client
