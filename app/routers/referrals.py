from psycopg import Connection
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..db import get_conn
from ..repo import ambassador_by_code, referral_for
from ..schemas import RefereeType
from ..security import require_app
from ..util import now_utc

router = APIRouter(prefix="/v1", tags=["app"], dependencies=[Depends(require_app)])


class AttributeIn(BaseModel):
    code: str
    referee_type: RefereeType
    referee_ref: str = Field(min_length=1, description="The provider/driver id in the E Dry Cleaners system")
    referee_name: Optional[str] = None


@router.get("/codes/{code}")
def validate_code(code: str, conn: Connection = Depends(get_conn)):
    """Call from the signup screen so the user can see 'Referred by Shine' before submitting."""
    amb = ambassador_by_code(conn, code)
    if not amb:
        raise HTTPException(404, "Unknown or inactive referral code")
    return {"valid": True, "ambassador_name": amb["name"]}


@router.post("/referrals")
def attribute(body: AttributeIn, conn: Connection = Depends(get_conn)):
    """Call once when a provider/driver signs up with a code. First touch wins; safe to retry."""
    amb = ambassador_by_code(conn, body.code)
    if not amb:
        raise HTTPException(404, "Unknown or inactive referral code")
    with conn.transaction():
        cur = conn.execute(
            """INSERT INTO referrals (ambassador_id, referee_type, referee_ref, referee_name, signed_up_at)
               VALUES (%s, %s, %s, %s, %s)
               ON CONFLICT (referee_type, referee_ref) DO NOTHING RETURNING id""",
            (amb["id"], body.referee_type, body.referee_ref, body.referee_name, now_utc()),
        )
        created = cur.fetchone()
    if created:
        return {"attributed": True, "already_attributed": False, "referral_id": created["id"],
                "status": "signed_up"}
    existing = referral_for(conn, body.referee_type, body.referee_ref)
    return {"attributed": existing["ambassador_id"] == amb["id"], "already_attributed": True,
            "referral_id": existing["id"], "status": existing["status"]}
