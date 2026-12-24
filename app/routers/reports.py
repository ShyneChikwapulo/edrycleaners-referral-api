import csv
import io
from typing import Literal

from fastapi import APIRouter, Depends, Path, Query
from fastapi.responses import PlainTextResponse
from psycopg import Connection

from .. import payouts
from ..db import get_conn
from ..security import require_admin
from ..util import rands

router = APIRouter(prefix="/v1", tags=["admin"], dependencies=[Depends(require_admin)])

MONTH = r"^\d{4}-(0[1-9]|1[0-2])$"


def _as_json(conn: Connection, month: str) -> dict:
    closed, items = payouts.report(conn, month)
    total = sum(item["total_cents"] for item in items)
    return {"month": month, "closed": closed, "total_cents": total, "total": rands(total), "ambassadors": items}


@router.get("/payouts")
def get_payouts(
    month: str = Query(..., pattern=MONTH, description="YYYY-MM, South African time"),
    format: Literal["json", "csv"] = "json",
    conn: Connection = Depends(get_conn),
):
    """What a closed month paid, or what closing an open month now would pay."""
    if format == "json":
        return _as_json(conn, month)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["ambassador", "contact", "code", "bounty_zar", "commission_zar", "reversals_zar", "total_zar",
                "carried_in_zar", "carried_out_zar"])
    for i in payouts.report(conn, month)[1]:
        w.writerow([i["name"], i["contact"] or "", i["code"]] + [i[key] / 100 for key in (
            "bounty_cents", "commission_cents", "reversal_cents", "total_cents",
            "carried_in_cents", "carried_out_cents")])
    return PlainTextResponse(buf.getvalue(), media_type="text/csv")


@router.post("/payouts/{month}/close")
def close_month(month: str = Path(..., pattern=MONTH), conn: Connection = Depends(get_conn)):
    """Record a finished month as paid. Safe to repeat."""
    payouts.close(conn, month)
    return _as_json(conn, month)
