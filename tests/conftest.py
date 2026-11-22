from __future__ import annotations

import warnings
from datetime import date, timedelta

import pytest

warnings.filterwarnings("ignore", category=DeprecationWarning)

from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import Settings  # noqa: E402
from app.core.database import Database  # noqa: E402
from app.core.security import PasswordHasher  # noqa: E402
from app.main import create_app  # noqa: E402
from app.seed import seed  # noqa: E402


@pytest.fixture()
def database(tmp_path) -> Database:
    db = Database("sqlite://")
    db.create_all()
    seed(db, hasher=PasswordHasher(1_000))
    return db


@pytest.fixture()
def client(database, tmp_path) -> TestClient:
    settings = Settings(auto_seed=False, password_hash_iterations=1_000, static_dir=tmp_path / "static")
    app = create_app(settings, database)
    with TestClient(app) as test_client:
        yield test_client


def login(client: TestClient, email: str, password: str) -> dict[str, str]:
    response = client.post("/api/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture()
def client_headers(client) -> dict[str, str]:
    return login(client, "client@hotel.ua", "client123")


@pytest.fixture()
def admin_headers(client) -> dict[str, str]:
    return login(client, "admin@hotel.ua", "admin123")


def next_weekday(weekday: int, min_days_ahead: int = 60) -> date:
    """First date with the given weekday (0=Mon) at least ``min_days_ahead`` days from today."""
    day = date.today() + timedelta(days=min_days_ahead)
    while day.weekday() != weekday:
        day += timedelta(days=1)
    return day
