from fastapi import APIRouter, Depends, HTTPException
from psycopg import Connection

from ..db import get_conn
from ..events import ApprovedIn, EventIn, OrderCompletedIn, OrderRefundedIn, receive
from ..observability import emit
from ..security import require_app

router = APIRouter(prefix="/v1/events", tags=["events"], dependencies=[Depends(require_app)])


def _handle(conn: Connection, kind: str, body: EventIn) -> dict:
    """Apply the event, then log what happened to it (after the transaction has ended)."""
    try:
        result = receive(conn, kind, body)
    except HTTPException as refused:
        emit("event", kind=kind, event_id=body.event_id, outcome="rejected", reason=refused.detail)
        raise
    emit("event", kind=kind, event_id=body.event_id, outcome=result["outcome"])
    return result


@router.post("/approved")
def approved(body: ApprovedIn, conn: Connection = Depends(get_conn)):
    """Send when the verification team approves ANY provider/driver; starts the commission window."""
    return _handle(conn, "approved", body)


@router.post("/order-completed")
def order_completed(body: OrderCompletedIn, conn: Connection = Depends(get_conn)):
    """Send for EVERY completed order; only referred partners earn commission."""
    return _handle(conn, "order_completed", body)


@router.post("/order-refunded")
def order_refunded(body: OrderRefundedIn, conn: Connection = Depends(get_conn)):
    """Claw back commission for a refunded order, in full or in parts."""
    return _handle(conn, "order_refunded", body)
