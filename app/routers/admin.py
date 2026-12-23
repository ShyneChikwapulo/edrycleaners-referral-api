import secrets
from psycopg import Connection
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .. import config
from ..db import get_conn
from ..security import require_admin
from ..util import now_utc

router = APIRouter(prefix="/v1/ambassadors", tags=["admin"], dependencies=[Depends(require_admin)])

_CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # no 0/O/1/I/L lookalikes


class AmbassadorIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    contact: Optional[str] = Field(None, max_length=100)
    commission_bps: Optional[int] = Field(None, ge=0, le=10000, description="1000 = 10%")
    window_months: Optional[int] = Field(None, ge=0, le=120)
    bounty_cents: Optional[int] = Field(None, ge=0)


def _make_code(conn: Connection, name: str) -> str:
    stem = "".join(c for c in name.upper() if c.isalpha())[:5] or "AMB"
    for _ in range(20):
        code = f"{stem}-{''.join(secrets.choice(_CODE_ALPHABET) for _ in range(4))}"
        if not conn.execute("SELECT 1 FROM ambassadors WHERE code = %s", (code,)).fetchone():
            return code
    raise HTTPException(500, "Could not generate a unique code")


@router.post("", status_code=201)
def create_ambassador(body: AmbassadorIn, conn: Connection = Depends(get_conn)):
    """Create an ambassador. Unset terms fall back to the configured defaults."""
    terms = {
        "commission_bps": body.commission_bps if body.commission_bps is not None else config.default_commission_bps(),
        "window_months": body.window_months if body.window_months is not None else config.default_window_months(),
        "bounty_cents": body.bounty_cents if body.bounty_cents is not None else config.default_bounty_cents(),
    }
    code = _make_code(conn, body.name)
    token = secrets.token_urlsafe(24)
    with conn.transaction():
        cur = conn.execute(
            """INSERT INTO ambassadors
               (name, contact, code, dashboard_token, commission_bps, window_months, bounty_cents, created_at)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id""",
            (body.name, body.contact, code, token, terms["commission_bps"], terms["window_months"],
             terms["bounty_cents"], now_utc()),
        )
        ambassador_id = cur.fetchone()["id"]
    return {"id": ambassador_id, "name": body.name, "code": code, "dashboard_token": token, **terms}


@router.get("")
def list_ambassadors(conn: Connection = Depends(get_conn)):
    rows = conn.execute(
        """SELECT a.id, a.name, a.code, a.commission_bps, a.window_months, a.bounty_cents, a.active,
                  COUNT(r.id) AS referrals,
                  COUNT(r.id) FILTER (WHERE r.status = 'approved') AS approved
           FROM ambassadors a LEFT JOIN referrals r ON r.ambassador_id = a.id
           GROUP BY a.id ORDER BY a.id"""
    ).fetchall()
    return [dict(r) for r in rows]
