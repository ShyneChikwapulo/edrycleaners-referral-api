import csv
import io
from psycopg import Connection
from typing import Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import PlainTextResponse

from ..db import get_conn
from ..security import require_admin
from ..util import rands

router = APIRouter(prefix="/v1", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get("/payouts")
def payouts(
    month: str = Query(..., pattern=r"^\d{4}-\d{2}$", description="Earning month, YYYY-MM"),
    format: Literal["json", "csv"] = "json",
    conn: Connection = Depends(get_conn),
):
    """What each ambassador is owed for a month (pay by the 7th of the following month)."""
    rows = conn.execute(
        """SELECT a.id, a.name, a.contact, a.code,
                  COALESCE(SUM(CASE WHEN l.kind = 'bounty' THEN l.amount_cents END), 0)::bigint AS bounty_cents,
                  COALESCE(SUM(CASE WHEN l.kind = 'commission' THEN l.amount_cents END), 0)::bigint AS commission_cents,
                  COALESCE(SUM(CASE WHEN l.kind = 'reversal' THEN l.amount_cents END), 0)::bigint AS reversal_cents,
                  SUM(l.amount_cents)::bigint AS total_cents
           FROM ledger l JOIN ambassadors a ON a.id = l.ambassador_id
           WHERE l.payout_month = %s
           GROUP BY a.id HAVING SUM(l.amount_cents) <> 0
           ORDER BY total_cents DESC""",
        (month,),
    ).fetchall()
    items = [dict(r) for r in rows]
    if format == "csv":
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["ambassador", "contact", "code", "bounty_zar", "commission_zar", "reversals_zar", "total_zar"])
        for i in items:
            w.writerow([i["name"], i["contact"] or "", i["code"], i["bounty_cents"] / 100,
                        i["commission_cents"] / 100, i["reversal_cents"] / 100, i["total_cents"] / 100])
        return PlainTextResponse(buf.getvalue(), media_type="text/csv")
    total = sum(i["total_cents"] for i in items)
    return {"month": month, "total_cents": total, "total": rands(total), "ambassadors": items}
