import sqlite3
from typing import Iterator

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS ambassadors (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL,
    contact         TEXT,
    code            TEXT NOT NULL UNIQUE,
    dashboard_token TEXT NOT NULL UNIQUE,
    commission_bps  INTEGER NOT NULL CHECK (commission_bps BETWEEN 0 AND 10000),
    window_months   INTEGER NOT NULL CHECK (window_months >= 0),
    bounty_cents    INTEGER NOT NULL CHECK (bounty_cents >= 0),
    active          INTEGER NOT NULL DEFAULT 1,
    created_at      TEXT NOT NULL
);

-- One row per referred provider/driver. First touch wins: a partner can only
-- ever be attributed to one ambassador.
CREATE TABLE IF NOT EXISTS referrals (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    ambassador_id INTEGER NOT NULL REFERENCES ambassadors(id),
    referee_type  TEXT NOT NULL CHECK (referee_type IN ('provider', 'driver')),
    referee_ref   TEXT NOT NULL,          -- the user/provider id in the E Dry Cleaners system
    referee_name  TEXT,
    status        TEXT NOT NULL DEFAULT 'signed_up' CHECK (status IN ('signed_up', 'approved')),
    signed_up_at  TEXT NOT NULL,
    approved_at   TEXT,
    UNIQUE (referee_type, referee_ref)
);

-- Append-only money ledger, integer cents (ZAR). Never update or delete rows;
-- corrections are new rows. UNIQUE makes every event safe to retry.
CREATE TABLE IF NOT EXISTS ledger (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    ambassador_id INTEGER NOT NULL REFERENCES ambassadors(id),
    referral_id   INTEGER NOT NULL REFERENCES referrals(id),
    kind          TEXT NOT NULL CHECK (kind IN ('bounty', 'commission', 'reversal')),
    amount_cents  INTEGER NOT NULL,
    order_ref     TEXT NOT NULL DEFAULT '',
    occurred_at   TEXT NOT NULL,
    payout_month  TEXT NOT NULL,          -- YYYY-MM the entry counts towards
    UNIQUE (referral_id, kind, order_ref)
);
CREATE INDEX IF NOT EXISTS idx_ledger_month ON ledger (payout_month, ambassador_id);
"""


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(config.db_path(), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def init_db() -> None:
    conn = connect()
    try:
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()


def get_conn() -> Iterator[sqlite3.Connection]:
    """FastAPI dependency: one connection per request."""
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()
