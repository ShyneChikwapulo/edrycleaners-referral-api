"""Small query helpers shared by the routers."""
from psycopg import Connection
from typing import Optional


def ambassador_by_code(conn: Connection, code: str) -> Optional[dict]:
    """Active ambassador for a referral code (case-insensitive)."""
    return conn.execute(
        "SELECT * FROM ambassadors WHERE code = %s AND active = 1", (code.strip().upper(),)
    ).fetchone()


def referral_for(conn: Connection, referee_type: str, referee_ref: str) -> Optional[dict]:
    return conn.execute(
        "SELECT * FROM referrals WHERE referee_type = %s AND referee_ref = %s", (referee_type, referee_ref)
    ).fetchone()


def ambassador_by_id(conn: Connection, ambassador_id: int) -> dict:
    return conn.execute("SELECT * FROM ambassadors WHERE id = %s", (ambassador_id,)).fetchone()
