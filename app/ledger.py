import sqlite3
from datetime import datetime

from .util import iso, month_of


def insert_entry(conn: sqlite3.Connection, ambassador_id: int, referral_id: int, kind: str,
                 amount_cents: int, order_ref: str, when: datetime) -> bool:
    """Append a ledger row. Returns False if the identical entry already exists (safe retry)."""
    cur = conn.execute(
        """INSERT OR IGNORE INTO ledger
           (ambassador_id, referral_id, kind, amount_cents, order_ref, occurred_at, payout_month)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (ambassador_id, referral_id, kind, amount_cents, order_ref, iso(when), month_of(when)),
    )
    return cur.rowcount == 1
