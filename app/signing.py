"""HMAC-SHA256 request signing for the E Dry Cleaners -> referral API webhooks.

The signature covers the time, method, path and body, so a captured request cannot be replayed
to another endpoint, or to the same one after TOLERANCE_SECONDS.
"""
import hashlib
import hmac
import time
from typing import Optional

from fastapi import Header, HTTPException, Request

from . import config

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
TOLERANCE_SECONDS = 300


def sign(secret: str, method: str, path: str, timestamp: str, body: bytes) -> str:
    message = f"{timestamp}\n{method}\n{path}\n".encode() + body
    return "sha256=" + hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


def _is_recent(timestamp: str) -> bool:
    """Unix seconds. The length and ASCII checks keep int() from raising on hostile input."""
    if not (len(timestamp) <= 12 and timestamp.isascii() and timestamp.isdigit()):
        return False
    return abs(time.time() - int(timestamp)) <= TOLERANCE_SECONDS


async def require_signature(request: Request, x_signature: Optional[str] = Header(None),
                            x_timestamp: Optional[str] = Header(None)) -> None:
    """No-op when WEBHOOK_SECRET is unset or the request can't change state."""
    secret = config.webhook_secret()
    if not secret or request.method in SAFE_METHODS:
        return
    if not x_timestamp or not _is_recent(x_timestamp):
        raise HTTPException(401, "Missing or expired X-Timestamp")
    expected = sign(secret, request.method, request.url.path, x_timestamp, await request.body())
    if not x_signature or not hmac.compare_digest(x_signature.encode(), expected.encode()):
        raise HTTPException(401, "Invalid or missing X-Signature")
