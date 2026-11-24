import secrets
from typing import Optional

from fastapi import Header, HTTPException

from . import config


def _matches(supplied: Optional[str], expected: str) -> bool:
    """Constant-time comparison (bytes, so odd characters can't raise)."""
    return bool(supplied) and secrets.compare_digest(supplied.encode(), expected.encode())


def require_app(x_api_key: Optional[str] = Header(None)) -> None:
    """Server-to-server calls from the E Dry Cleaners backend."""
    if not _matches(x_api_key, config.app_api_key()):
        raise HTTPException(401, "Invalid or missing X-API-Key")


def require_admin(x_admin_key: Optional[str] = Header(None)) -> None:
    """Founder / admin calls."""
    if not _matches(x_admin_key, config.admin_api_key()):
        raise HTTPException(401, "Invalid or missing X-Admin-Key")
