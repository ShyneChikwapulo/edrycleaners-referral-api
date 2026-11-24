import sqlite3

import pytest

from app import db


@pytest.fixture()
def conn(tmp_path, monkeypatch):
    monkeypatch.setenv("REFERRAL_DB", str(tmp_path / "t.db"))
    db.init_db()
    c = db.connect()
    yield c
    c.close()


def test_init_db_creates_tables_and_is_repeatable(conn):
    db.init_db()  # second run must not fail
    names = {r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"ambassadors", "referrals", "ledger"} <= names


def test_ledger_rejects_duplicate_entries(conn):
    conn.execute(
        "INSERT INTO ambassadors (name, code, dashboard_token, commission_bps, window_months, bounty_cents, created_at)"
        " VALUES ('A', 'A-1', 't', 1000, 12, 0, 'now')"
    )
    conn.execute(
        "INSERT INTO referrals (ambassador_id, referee_type, referee_ref, signed_up_at) VALUES (1, 'provider', 'p1', 'now')"
    )
    row = "INSERT INTO ledger (ambassador_id, referral_id, kind, amount_cents, order_ref, occurred_at, payout_month)" \
          " VALUES (1, 1, 'commission', 100, 'O1', 'now', '2026-01')"
    conn.execute(row)
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(row)
