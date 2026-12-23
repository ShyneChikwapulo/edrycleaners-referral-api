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
from ..util import to_utc

router = APIRouter(prefix="/v1/events", tags=["events"], dependencies=[Depends(require_app)])


class OrderRefundedIn(BaseModel):
    referee_type: RefereeType
    referee_ref: str
    order_ref: str = Field(min_length=1)
    platform_revenue_reversed_cents: Optional[int] = Field(
        None, ge=0, description="Omit for a full reversal; otherwise the revenue E Dry gave back"
    )
    refunded_at: Optional[datetime] = None


@router.post("/order-refunded")
def order_refunded(body: OrderRefundedIn, conn: Connection = Depends(get_conn)):
    """Claw back commission for a refunded order (full by default, or partial). Safe to retry."""
    ref = referral_for(conn, body.referee_type, body.referee_ref)
    if not ref:
        return {"outcome": "not_attributed"}
    original = conn.execute(
        "SELECT amount_cents FROM ledger WHERE referral_id = %s AND kind = 'commission' AND order_ref = %s",
        (ref["id"], body.order_ref),
    ).fetchone()
    if not original:
        return {"outcome": "no_commission_to_reverse"}
    amb = ambassador_by_id(conn, ref["ambassador_id"])
    if body.platform_revenue_reversed_cents is None:
        amount = original["amount_cents"]
    else:
        amount = min(original["amount_cents"], body.platform_revenue_reversed_cents * amb["commission_bps"] // 10000)
    with conn.transaction():
        created = insert_entry(conn, amb["id"], ref["id"], "reversal", -amount, body.order_ref,
                               to_utc(body.refunded_at))
    return {"outcome": "reversed" if created else "duplicate", "reversal_cents": -amount}
