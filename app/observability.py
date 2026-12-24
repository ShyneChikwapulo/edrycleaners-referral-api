"""JSON logs on stdout, one line each, tied together by a request id.

Only ids, routes, outcomes and timings are logged: never bodies, headers, raw paths or names.
"""
import json
import logging
import re
import sys
import time
import uuid
from contextvars import ContextVar
from datetime import datetime, timezone

request_id: ContextVar[str] = ContextVar("request_id", default="-")
log = logging.getLogger("referral")
SAFE_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {"time": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
                 "level": record.levelname, "message": record.getMessage(), **getattr(record, "fields", {})}
        return json.dumps(entry)


def configure() -> None:
    if not log.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonFormatter())
        log.addHandler(handler)
        log.setLevel(logging.INFO)
        log.propagate = False


def emit(message: str, **fields) -> None:
    log.info(message, extra={"fields": {"request_id": request_id.get(), **fields}})


class RequestLog:
    """ASGI middleware: assigns the request id and logs one line when the request finishes."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        supplied = dict(scope["headers"]).get(b"x-request-id", b"").decode("latin-1")
        current = supplied if SAFE_ID.fullmatch(supplied) else uuid.uuid4().hex
        token = request_id.set(current)
        start, status = time.perf_counter(), 500

        async def send_with_id(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                message["headers"] = [*message.get("headers", []), (b"x-request-id", current.encode())]
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        finally:
            # the route template, not the path: a path can carry a referral code
            route = getattr(scope.get("route"), "path", "unmatched")
            emit("request", method=scope["method"], route=route, status=status,
                 duration_ms=round((time.perf_counter() - start) * 1000, 2))
            request_id.reset(token)
