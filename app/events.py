"""Event inbox: every event from a referred partner is recorded and applied exactly once.

All of it runs in one transaction holding a lock on the partner's referral row, so one partner's
events are processed one at a time. An event whose prerequisite has not arrived stays `pending`
and is applied in the same transaction as the event it was waiting for.
"""
import hashlib
import json
from datetime import datetime
from typing import Optional

from fastapi import HTTPException
from psycopg import Connection
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from .ledger import insert_entry
from .schemas import RefereeType
from .util import add_months, now_utc, to_utc


class EventIn(BaseModel):
    event_id: Optional[str] = Field(
        None, min_length=1, max_length=200,
        description="Unique per event. Without it, events with identical contents count as one.")
    referee_type: RefereeType
    referee_ref: str


class ApprovedIn(EventIn):
    approved_at: Optional[datetime] = None


class OrderCompletedIn(EventIn):
    order_ref: str = Field(min_length=1, description="Unique order id")
    platform_revenue_cents: int = Field(ge=0, description="What E Dry earned on this order")
    completed_at: Optional[datetime] = None


class OrderRefundedIn(EventIn):
    order_ref: str = Field(min_length=1)
    platform_revenue_reversed_cents: Optional[int] = Field(
        None, ge=0, description="Omit to reverse everything left on the order")
    refunded_at: Optional[datetime] = None


# kind -> (model, the timestamp that defaults to the time of receipt)
KINDS = {
    "approved": (ApprovedIn, "approved_at"),
    "order_completed": (OrderCompletedIn, "completed_at"),
    "order_refunded": (OrderRefundedIn, "refunded_at"),
}


def _fingerprint(kind: str, body: EventIn) -> str:
    content = [kind, body.model_dump(mode="json", exclude={"event_id"})]
    return hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()


def _approved(conn: Connection, ref: dict, event_id: str, body: ApprovedIn) -> dict:
    if ref["status"] == "approved":
        return {"outcome": "duplicate"}
    when = to_utc(body.approved_at)
    conn.execute("UPDATE referrals SET status = 'approved', approved_at = %s WHERE id = %s", (when, ref["id"]))
    ref.update(status="approved", approved_at=when)
    if ref["bounty_cents"] > 0:
        insert_entry(conn, ref["ambassador_id"], ref["id"], "bounty", ref["bounty_cents"], "", when,
                     event_id)
    return {"outcome": "approved", "bounty_cents": ref["bounty_cents"]}


def _order_completed(conn: Connection, ref: dict, event_id: str, body: OrderCompletedIn) -> Optional[dict]:
    if ref["status"] != "approved":
        return None
    when, approved_at = to_utc(body.completed_at), to_utc(ref["approved_at"])
    if when < approved_at or when > add_months(approved_at, ref["window_months"]):
        return {"outcome": "outside_window"}
    revenue, rate = body.platform_revenue_cents, ref["commission_bps"]
    amount = revenue * rate // 10000
    created = insert_entry(conn, ref["ambassador_id"], ref["id"], "commission", amount, body.order_ref, when,
                           event_id, revenue, rate)
    return {"outcome": "credited" if created else "duplicate", "commission_cents": amount}


def _order_refunded(conn: Connection, ref: dict, event_id: str, body: OrderRefundedIn) -> Optional[dict]:
    key = (ref["id"], body.order_ref)
    original = conn.execute(
        "SELECT revenue_cents, rate_bps FROM ledger"
        " WHERE referral_id = %s AND order_ref = %s AND kind = 'commission'", key).fetchone()
    if not original:
        order_seen = conn.execute(
            "SELECT 1 FROM events WHERE referral_id = %s AND order_ref = %s"
            " AND kind = 'order_completed' AND status = 'processed'", key).fetchone()
        return {"outcome": "no_commission_to_reverse"} if order_seen else None
    done = conn.execute(
        "SELECT COALESCE(SUM(revenue_cents), 0)::bigint AS revenue,"
        " COALESCE(-SUM(amount_cents), 0)::bigint AS amount FROM ledger"
        " WHERE referral_id = %s AND order_ref = %s AND kind = 'reversal'", key).fetchone()
    left = original["revenue_cents"] - done["revenue"]
    asked = body.platform_revenue_reversed_cents
    revenue = left if asked is None else min(asked, left)
    # Round on the cumulative refund, so several part-refunds equal one refund of their sum.
    amount = (done["revenue"] + revenue) * original["rate_bps"] // 10000 - done["amount"]
    insert_entry(conn, ref["ambassador_id"], ref["id"], "reversal", -amount, body.order_ref,
                 to_utc(body.refunded_at), event_id, revenue, original["rate_bps"])
    return {"outcome": "reversed", "reversal_cents": -amount}


HANDLERS = {"approved": _approved, "order_completed": _order_completed, "order_refunded": _order_refunded}


def _apply(conn: Connection, ref: dict, kind: str, event_id: str, body: EventIn) -> Optional[dict]:
    result = HANDLERS[kind](conn, ref, event_id, body)
    if result is not None:
        conn.execute("UPDATE events SET status = 'processed', result = %s, processed_at = clock_timestamp()"
                     " WHERE event_id = %s", (Jsonb(result), event_id))
    return result


def _drain(conn: Connection, ref: dict) -> None:
    """Apply waiting events, oldest first, until nothing else can move."""
    progressed = True
    while progressed:
        progressed = False
        waiting = conn.execute(
            "SELECT event_id, kind, payload FROM events WHERE referral_id = %s AND status = 'pending'"
            " ORDER BY received_at", (ref["id"],)).fetchall()
        for row in waiting:
            body = KINDS[row["kind"]][0].model_validate(row["payload"])
            if _apply(conn, ref, row["kind"], row["event_id"], body) is not None:
                progressed = True


def _replay(stored: dict) -> dict:
    """What a redelivery is told. Nothing is applied again."""
    if stored["status"] == "pending":
        return {"outcome": "pending"}
    result = stored["result"]
    if result["outcome"] == "approved":
        return {"outcome": "duplicate"}
    if result["outcome"] in ("credited", "reversed"):
        return {**result, "outcome": "duplicate"}
    return result


def receive(conn: Connection, kind: str, body: EventIn) -> dict:
    fingerprint = _fingerprint(kind, body)
    event_id = body.event_id or f"sha256:{fingerprint}"
    order_ref = getattr(body, "order_ref", "")
    stamp = KINDS[kind][1]
    if getattr(body, stamp) is None:
        body = body.model_copy(update={stamp: now_utc()})

    with conn.transaction():
        ref = conn.execute(
            "SELECT r.*, a.commission_bps, a.window_months, a.bounty_cents"
            " FROM referrals r JOIN ambassadors a ON a.id = r.ambassador_id"
            " WHERE r.referee_type = %s AND r.referee_ref = %s FOR UPDATE OF r",
            (body.referee_type, body.referee_ref)).fetchone()
        if not ref:
            return {"outcome": "not_attributed"}  # nothing is stored about unreferred partners

        # one read: this id, an earlier report of this order, and whether anything is waiting
        seen = conn.execute(
            "SELECT * FROM events WHERE event_id = %s OR (referral_id = %s"
            " AND (status = 'pending' OR (kind = 'order_completed' AND order_ref = %s)))",
            (event_id, ref["id"], order_ref)).fetchall()
        mine = [row for row in seen if row["referral_id"] == ref["id"]]
        stored = next((row for row in seen if row["event_id"] == event_id), None)
        if stored:
            if stored["fingerprint"] != fingerprint:
                raise HTTPException(409, "event_id was already used for a different event")
            return _replay(stored)

        if kind == "order_completed":
            other = next((row for row in mine
                          if row["kind"] == "order_completed" and row["order_ref"] == order_ref), None)
            if other and other["payload"]["platform_revenue_cents"] != body.platform_revenue_cents:
                raise HTTPException(409, "order_ref was already reported with different revenue")

        inserted = conn.execute(
            "INSERT INTO events (event_id, kind, referral_id, order_ref, payload, fingerprint)"
            " VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT (event_id) DO NOTHING",
            (event_id, kind, ref["id"], order_ref, Jsonb(body.model_dump(mode="json")), fingerprint))
        if inserted.rowcount == 0:  # another partner's request took this id a moment ago
            raise HTTPException(409, "event_id was already used for a different event")

        result = _apply(conn, ref, kind, event_id, body)
        if result is None:
            return {"outcome": "pending"}
        if any(row["status"] == "pending" for row in mine):
            _drain(conn, ref)
        return result
