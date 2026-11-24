"""Small query helpers shared by the routers."""
import sqlite3
from typing import Optional


def ambassador_by_code(conn: sqlite3.Connection, code: str) -> Optional[sqlite3.Row]:
    """Active ambassador for a referral code (case-insensitive)."""
    return conn.execute(
        "SELECT * FROM ambassadors WHERE code = ? AND active = 1", (code.strip().upper(),)
    ).fetchone()


def referral_for(conn: sqlite3.Connection, referee_type: str, referee_ref: str) -> Optional[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM referrals WHERE referee_type = ? AND referee_ref = ?", (referee_type, referee_ref)
    ).fetchone()


def ambassador_by_id(conn: sqlite3.Connection, ambassador_id: int) -> sqlite3.Row:
    return conn.execute("SELECT * FROM ambassadors WHERE id = ?", (ambassador_id,)).fetchone()
