import os
import shutil
import uuid

import psycopg
import pytest

from app.migrate import MIGRATIONS, migrate

URL = os.getenv("TEST_DATABASE_URL", "postgresql://referral:local-dev-only@localhost:5433/referral")


@pytest.fixture()
def conn():
    """A throwaway schema per test, so tests never share tables."""
    schema = f"t_{uuid.uuid4().hex}"
    with psycopg.connect(URL, autocommit=True) as admin:
        admin.execute(f"CREATE SCHEMA {schema}")
        try:
            with psycopg.connect(URL, autocommit=True, options=f"-c search_path={schema}") as c:
                yield c
        finally:
            admin.execute(f"DROP SCHEMA {schema} CASCADE")


def table(conn, name):
    return conn.execute("SELECT to_regclass(%s)", (name,)).fetchone()[0]


def test_migrations_apply_exactly_once(conn):
    assert migrate(conn) == ["001_initial.sql", "002_event_inbox.sql", "003_payout_runs.sql"]
    assert migrate(conn) == []
    assert all(table(conn, t) for t in ("ambassadors", "referrals", "ledger"))


def test_schema_keeps_the_ledger_unique_constraint(conn):
    migrate(conn)
    conn.execute(
        "INSERT INTO ambassadors (name, code, dashboard_token, commission_bps, window_months,"
        " bounty_cents, created_at) VALUES ('A', 'A-1', 't', 1000, 12, 0, now())"
    )
    conn.execute(
        "INSERT INTO referrals (ambassador_id, referee_type, referee_ref, signed_up_at)"
        " VALUES (1, 'provider', 'p1', now())"
    )
    row = (
        "INSERT INTO ledger (ambassador_id, referral_id, kind, amount_cents, order_ref,"
        " occurred_at, payout_month) VALUES (1, 1, 'commission', 100, 'O1', now(), '2026-01')"
    )
    conn.execute(row)
    with pytest.raises(psycopg.errors.UniqueViolation):
        conn.execute(row)


def test_a_failing_migration_leaves_nothing_behind(conn, tmp_path):
    shutil.copy(MIGRATIONS / "001_initial.sql", tmp_path)
    (tmp_path / "002_broken.sql").write_text("CREATE TABLE half (id INT); SELECT no_such_function();")
    with pytest.raises(psycopg.errors.UndefinedFunction):
        migrate(conn, tmp_path)
    assert table(conn, "half") is None
    assert table(conn, "ambassadors") is None
