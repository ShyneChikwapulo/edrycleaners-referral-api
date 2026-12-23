from psycopg import Connection
from datetime import datetime

from .util import month_of


def insert_entry(conn: Connection, ambassador_id: int, referral_id: int, kind: str,
                 amount_cents: int, order_ref: str, when: datetime) -> bool:
    """Append a ledger row. Returns False if the identical entry already exists (safe retry)."""
    cur = conn.execute(
        """INSERT INTO ledger
           (ambassador_id, referral_id, kind, amount_cents, order_ref, occurred_at, payout_month)
           VALUES (%s, %s, %s, %s, %s, %s, %s)
           ON CONFLICT (referral_id, kind, order_ref) DO NOTHING""",
        (ambassador_id, referral_id, kind, amount_cents, order_ref, when, month_of(when)),
    )
    return cur.rowcount == 1
