from psycopg import Connection
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ..db import get_conn
from ..ledger import insert_entry
from ..repo import ambassador_by_id, referral_for
from ..schemas import RefereeType
from ..security import require_app
from ..util import add_months, to_utc

router = APIRouter(prefix="/v1/events", tags=["events"], dependencies=[Depends(require_app)])


class OrderCompletedIn(BaseModel):
    referee_type: RefereeType
    referee_ref: str
    order_ref: str = Field(min_length=1, description="Unique order id; makes retries safe")
    platform_revenue_cents: int = Field(ge=0, description="What E Dry earned on this order, e.g. its 25% cut")
    completed_at: Optional[datetime] = None


@router.post("/order-completed")
def order_completed(body: OrderCompletedIn, conn: Connection = Depends(get_conn)):
    """Send for EVERY completed order; only referred, approved partners earn the ambassador commission.

    Commission = platform_revenue_cents x the ambassador's rate, and only for orders completed inside
    the commission window that starts at the partner's approval.
    """
    ref = referral_for(conn, body.referee_type, body.referee_ref)
    if not ref:
        return {"outcome": "not_attributed"}
    if ref["status"] != "approved":
        return {"outcome": "not_approved"}
    amb = ambassador_by_id(conn, ref["ambassador_id"])
    when = to_utc(body.completed_at)
    approved_at = to_utc(ref["approved_at"])
    if when < approved_at or when > add_months(approved_at, amb["window_months"]):
        return {"outcome": "outside_window"}
    amount = body.platform_revenue_cents * amb["commission_bps"] // 10000
    with conn.transaction():
        created = insert_entry(conn, amb["id"], ref["id"], "commission", amount, body.order_ref, when)
    return {"outcome": "credited" if created else "duplicate", "commission_cents": amount}
