from fastapi import APIRouter, Depends
from psycopg import Connection

from ..db import get_conn
from ..events import ApprovedIn, OrderCompletedIn, OrderRefundedIn, receive
from ..security import require_app

router = APIRouter(prefix="/v1/events", tags=["events"], dependencies=[Depends(require_app)])


@router.post("/approved")
def approved(body: ApprovedIn, conn: Connection = Depends(get_conn)):
    """Send when the verification team approves ANY provider/driver; starts the commission window."""
    return receive(conn, "approved", body)


@router.post("/order-completed")
def order_completed(body: OrderCompletedIn, conn: Connection = Depends(get_conn)):
    """Send for EVERY completed order; only referred partners earn commission."""
    return receive(conn, "order_completed", body)


@router.post("/order-refunded")
def order_refunded(body: OrderRefundedIn, conn: Connection = Depends(get_conn)):
    """Claw back commission for a refunded order, in full or in parts."""
    return receive(conn, "order_refunded", body)
