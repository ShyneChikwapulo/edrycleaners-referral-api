"""Outside development the service must not start with missing, shared or guessable secrets."""
import pytest
from fastapi.testclient import TestClient

from app import config

GOOD = {"APP_API_KEY": "a" * 32, "ADMIN_API_KEY": "b" * 32, "WEBHOOK_SECRET": "c" * 32,
        "DATABASE_URL": "postgresql://referral:a-real-password@db:5432/referral"}


@pytest.fixture()
def production(monkeypatch):
    monkeypatch.delenv("APP_ENV", raising=False)  # unset must mean the strict mode
    for name, value in GOOD.items():
        monkeypatch.setenv(name, value)
    return monkeypatch


def test_the_app_will_not_start_unconfigured(database, monkeypatch):
    for name in ("APP_ENV", "APP_API_KEY", "ADMIN_API_KEY", "WEBHOOK_SECRET"):
        monkeypatch.delenv(name, raising=False)
    from app.main import app

    with pytest.raises(RuntimeError, match="APP_API_KEY"):
        with TestClient(app):
            pass


def test_good_settings_are_accepted(production):
    config.check()


@pytest.mark.parametrize("name, value", [
    ("APP_API_KEY", ""),
    ("APP_API_KEY", "dev-app-key"),
    ("ADMIN_API_KEY", "short"),
    ("ADMIN_API_KEY", "a" * 32),  # same as the app key
    ("WEBHOOK_SECRET", ""),
    ("DATABASE_URL", ""),
    ("DATABASE_URL", "postgresql://referral:local-dev-only@localhost:5433/referral"),
])
def test_an_unsafe_setting_is_refused(production, name, value):
    production.setenv(name, value)
    with pytest.raises(RuntimeError, match=name):
        config.check()


def test_the_error_never_prints_a_secret(production):
    production.setenv("ADMIN_API_KEY", "hunter2")
    with pytest.raises(RuntimeError) as refused:
        config.check()
    assert "hunter2" not in str(refused.value)
