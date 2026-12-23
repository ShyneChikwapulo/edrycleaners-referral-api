from psycopg import Connection
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ..db import get_conn
from ..ledger import insert_entry
from ..repo import ambassador_by_id, referral_for
from ..schemas import RefereeType
from ..security import require_app
from ..util import to_utc

router = APIRouter(prefix="/v1/events", tags=["events"], dependencies=[Depends(require_app)])


class ApprovedIn(BaseModel):
    referee_type: RefereeType
    referee_ref: str
    approved_at: Optional[datetime] = None


@router.post("/approved")
def approved(body: ApprovedIn, conn: Connection = Depends(get_conn)):
    """Send when the verification team approves ANY provider/driver; non-referred ones are ignored.

    Marks the referral approved (this starts the commission window) and pays the one-off bounty if
    the ambassador has one.
    """
    ref = referral_for(conn, body.referee_type, body.referee_ref)
    if not ref:
        return {"outcome": "not_attributed"}
    if ref["status"] == "approved":
        return {"outcome": "duplicate"}
    when = to_utc(body.approved_at)
    amb = ambassador_by_id(conn, ref["ambassador_id"])
    with conn.transaction():
        conn.execute("UPDATE referrals SET status = 'approved', approved_at = %s WHERE id = %s", (when, ref["id"]))
        if amb["bounty_cents"] > 0:
            insert_entry(conn, amb["id"], ref["id"], "bounty", amb["bounty_cents"], "", when)
    return {"outcome": "approved", "bounty_cents": amb["bounty_cents"]}
