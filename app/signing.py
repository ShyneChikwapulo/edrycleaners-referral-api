"""HMAC-SHA256 request signing for the E Dry Cleaners -> referral API webhooks."""
import hashlib
import hmac
from typing import Optional

from fastapi import Header, HTTPException, Request

from . import config

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def sign(secret: str, body: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


async def require_signature(request: Request, x_signature: Optional[str] = Header(None)) -> None:
    """No-op when WEBHOOK_SECRET is unset or the request can't change state."""
    secret = config.webhook_secret()
    if not secret or request.method in SAFE_METHODS:
        return
    expected = sign(secret, await request.body())
    if not x_signature or not hmac.compare_digest(x_signature.encode(), expected.encode()):
        raise HTTPException(401, "Invalid or missing X-Signature")
