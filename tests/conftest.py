import pytest
from fastapi.testclient import TestClient

from bench.tmpdb import temporary_database

_ENV = ["APP_API_KEY", "ADMIN_API_KEY", "WEBHOOK_SECRET", "DEFAULT_COMMISSION_BPS",
        "DEFAULT_WINDOW_MONTHS", "DEFAULT_BOUNTY_CENTS"]


@pytest.fixture()
def database(monkeypatch):
    with temporary_database() as url:
        monkeypatch.setenv("DATABASE_URL", url)
        yield url


@pytest.fixture()
def client(database, monkeypatch):
    """Fresh database and default settings for every test."""
    for name in _ENV:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("APP_ENV", "development")
    from app.main import app

    with TestClient(app) as c:
        yield c
