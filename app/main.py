from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI

from . import __version__, config
from .db import close_pool, init_db, open_pool
from .routers import admin, events, me, referrals, reports
from .signing import require_signature


@asynccontextmanager
async def lifespan(_: FastAPI):
    config.check()
    init_db()
    open_pool()
    try:
        yield
    finally:
        close_pool()


app = FastAPI(
    title="E Dry Cleaners - Referral & Ambassador API",
    version=__version__,
    description="Attribution, commission ledger and payout reporting for brand ambassadors.",
    lifespan=lifespan,
)

# Everything the E Dry Cleaners backend calls can be HMAC-signed (see docs/API.md).
signed = [Depends(require_signature)]

app.include_router(admin.router)
app.include_router(referrals.router, dependencies=signed)
app.include_router(events.router, dependencies=signed)
app.include_router(reports.router)
app.include_router(me.router)


@app.get("/health", tags=["meta"])
def health():
    return {"ok": True}
