from psycopg import Connection
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query

from ..db import get_conn
from ..util import rands

router = APIRouter(prefix="/v1/me", tags=["ambassador"])


@router.get("/statement")
def my_statement(
    month: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}$", description="Limit earnings to one month"),
    x_ambassador_token: Optional[str] = Header(None),
    conn: Connection = Depends(get_conn),
):
    """An ambassador's own dashboard data: their terms, referrals and earnings by month."""
    if not x_ambassador_token:
        raise HTTPException(401, "Missing X-Ambassador-Token")
    amb = conn.execute("SELECT * FROM ambassadors WHERE dashboard_token = %s", (x_ambassador_token,)).fetchone()
    if not amb:
        raise HTTPException(401, "Invalid token")
    refs = conn.execute(
        "SELECT id, referee_type, referee_name, status, signed_up_at, approved_at FROM referrals "
        "WHERE ambassador_id = %s ORDER BY id DESC",
        (amb["id"],),
    ).fetchall()
    where, args = "ambassador_id = %s", [amb["id"]]
    if month:
        where += " AND payout_month = %s"
        args.append(month)
    months = conn.execute(
        f"""SELECT payout_month AS month,
                   COALESCE(SUM(CASE WHEN kind = 'bounty' THEN amount_cents END), 0)::bigint AS bounty_cents,
                   COALESCE(SUM(CASE WHEN kind = 'commission' THEN amount_cents END), 0)::bigint AS commission_cents,
                   COALESCE(SUM(CASE WHEN kind = 'reversal' THEN amount_cents END), 0)::bigint AS reversal_cents,
                   SUM(amount_cents)::bigint AS total_cents
            FROM ledger WHERE {where} GROUP BY payout_month ORDER BY payout_month DESC""",
        args,
    ).fetchall()
    total = sum(m["total_cents"] for m in months)
    return {
        "ambassador": {"name": amb["name"], "code": amb["code"]},
        "terms": {"commission_pct": amb["commission_bps"] / 100, "window_months": amb["window_months"],
                  "bounty": rands(amb["bounty_cents"])},
        "referrals": [dict(r) for r in refs],
        "months": [dict(m) for m in months],
        "total_cents": total,
        "total": rands(total),
    }
