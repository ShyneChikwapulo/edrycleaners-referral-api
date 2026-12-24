from datetime import datetime
from typing import Optional

from psycopg import Connection

from .util import month_of


def insert_entry(conn: Connection, ambassador_id: int, referral_id: int, kind: str, amount_cents: int,
                 order_ref: str, when: datetime, event_id: str, revenue_cents: Optional[int] = None,
                 rate_bps: Optional[int] = None) -> bool:
    """Append a ledger row. Returns False if a uniqueness rule says it already exists."""
    cur = conn.execute(
        """INSERT INTO ledger
           (ambassador_id, referral_id, kind, amount_cents, order_ref, occurred_at, payout_month,
            event_id, revenue_cents, rate_bps)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
           ON CONFLICT DO NOTHING""",
        (ambassador_id, referral_id, kind, amount_cents, order_ref, when, month_of(when),
         event_id, revenue_cents, rate_bps),
    )
    return cur.rowcount == 1
