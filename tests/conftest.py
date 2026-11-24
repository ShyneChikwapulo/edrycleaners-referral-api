import pytest
from fastapi.testclient import TestClient

_ENV = ["APP_API_KEY", "ADMIN_API_KEY", "WEBHOOK_SECRET", "DEFAULT_COMMISSION_BPS",
        "DEFAULT_WINDOW_MONTHS", "DEFAULT_BOUNTY_CENTS"]


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """Fresh database and default settings for every test."""
    for name in _ENV:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("REFERRAL_DB", str(tmp_path / "t.db"))
    from app.main import app

    with TestClient(app) as c:
        yield c
