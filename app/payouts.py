"""Payout runs. Closing a month claims every unpaid ledger entry up to it, exactly once.

A negative balance is not paid out; it carries into the next run. An open month shows what
closing it now would pay, including anything earlier that has not been paid.
"""
from typing import Optional

from fastapi import HTTPException
from psycopg import Connection

from .util import month_of, now_utc

NOT_PAID = "NOT EXISTS (SELECT 1 FROM payout_items i WHERE i.ledger_id = l.id)"
UNPAID = f"SELECT ambassador_id, kind, amount_cents FROM ledger l WHERE payout_month <= %s AND {NOT_PAID}"
CLAIMED = ("SELECT ambassador_id, kind, amount_cents FROM ledger l"
           " JOIN payout_items i ON i.ledger_id = l.id WHERE i.month = %s")
PARTS = ("carried_in_cents", "bounty_cents", "commission_cents", "reversal_cents")


def _last_closed(conn: Connection) -> Optional[str]:
    return conn.execute("SELECT MAX(month) AS month FROM payout_runs").fetchone()["month"]


def _is_closed(conn: Connection, month: str) -> bool:
    return conn.execute("SELECT 1 FROM payout_runs WHERE month = %s", (month,)).fetchone() is not None


def _compute(conn: Connection, entries: str, month: str, previous: Optional[str]) -> list[dict]:
    """One line per ambassador with entries, or with a shortfall left by the `previous` run."""
    lines = conn.execute(
        f"""WITH entries AS ({entries}),
             sums AS (
               SELECT ambassador_id,
                 COALESCE(SUM(amount_cents) FILTER (WHERE kind = 'bounty'), 0)::bigint AS bounty_cents,
                 COALESCE(SUM(amount_cents) FILTER (WHERE kind = 'commission'), 0)::bigint AS commission_cents,
                 COALESCE(SUM(amount_cents) FILTER (WHERE kind = 'reversal'), 0)::bigint AS reversal_cents
               FROM entries GROUP BY ambassador_id),
             carried AS (
               SELECT ambassador_id, carried_out_cents AS carried_in_cents
               FROM payout_lines WHERE month = %s AND carried_out_cents < 0)
           SELECT ambassador_id,
                  COALESCE(carried_in_cents, 0) AS carried_in_cents,
                  COALESCE(bounty_cents, 0) AS bounty_cents,
                  COALESCE(commission_cents, 0) AS commission_cents,
                  COALESCE(reversal_cents, 0) AS reversal_cents
           FROM sums FULL JOIN carried USING (ambassador_id)""",
        (month, previous),
    ).fetchall()
    for line in lines:
        balance = sum(line[part] for part in PARTS)
        line["total_cents"], line["carried_out_cents"] = max(balance, 0), min(balance, 0)
    return lines


def close(conn: Connection, month: str) -> None:
    """Freeze what is owed for `month`. Closing a closed month changes nothing."""
    if month >= month_of(now_utc()):
        raise HTTPException(409, "Only a month that has ended can be closed")
    with conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(727002)")  # one close at a time
        if _is_closed(conn, month):
            return
        previous = _last_closed(conn)
        if previous and month < previous:
            raise HTTPException(409, f"Months close in order; {previous} is already closed")
        conn.execute("INSERT INTO payout_runs (month) VALUES (%s)", (month,))
        # Claim first, then total what was claimed, so an entry arriving mid-close waits for the next run.
        conn.execute(
            f"INSERT INTO payout_items (ledger_id, month)"
            f" SELECT id, %s FROM ledger l WHERE payout_month <= %s AND {NOT_PAID}", (month, month))
        for line in _compute(conn, CLAIMED, month, previous):
            conn.execute(
                "INSERT INTO payout_lines (month, ambassador_id, carried_in_cents, bounty_cents,"
                " commission_cents, reversal_cents, total_cents, carried_out_cents)"
                " VALUES (%(month)s, %(ambassador_id)s, %(carried_in_cents)s, %(bounty_cents)s,"
                " %(commission_cents)s, %(reversal_cents)s, %(total_cents)s, %(carried_out_cents)s)",
                {**line, "month": month})


def report(conn: Connection, month: str) -> tuple[bool, list[dict]]:
    """(is it closed, the lines), read from one consistent snapshot."""
    with conn.transaction():
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        closed, previous = _is_closed(conn, month), _last_closed(conn)
        if closed:
            lines = conn.execute("SELECT * FROM payout_lines WHERE month = %s", (month,)).fetchall()
        elif previous and month < previous:
            lines = []  # skipped month: its entries were paid by a later run
        else:
            lines = _compute(conn, UNPAID, month, previous)
        people = {row["id"]: row for row in conn.execute("SELECT id, name, contact, code FROM ambassadors")}

    keys = ("bounty_cents", "commission_cents", "reversal_cents", "total_cents",
            "carried_in_cents", "carried_out_cents")
    items = [
        {**people[line["ambassador_id"]], **{key: line[key] for key in keys}}
        for line in lines
        if line["total_cents"] or line["carried_in_cents"] or line["carried_out_cents"]
    ]
    return closed, sorted(items, key=lambda item: (-item["total_cents"], item["id"]))
