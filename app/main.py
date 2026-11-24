from contextlib import asynccontextmanager

from fastapi import FastAPI

from . import __version__
from .db import init_db
from .routers import admin, approvals, commissions, me, referrals, refunds, reports


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="E Dry Cleaners - Referral & Ambassador API",
    version=__version__,
    description="Attribution, commission ledger and payout reporting for brand ambassadors.",
    lifespan=lifespan,
)

app.include_router(admin.router)
app.include_router(referrals.router)
app.include_router(approvals.router)
app.include_router(commissions.router)
app.include_router(refunds.router)
app.include_router(reports.router)
app.include_router(me.router)


@app.get("/health", tags=["meta"])
def health():
    return {"ok": True}
