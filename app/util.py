import calendar
from datetime import datetime, timezone
from typing import Optional
from zoneinfo import ZoneInfo

BUSINESS_TZ = ZoneInfo("Africa/Johannesburg")


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def to_utc(dt: Optional[datetime]) -> datetime:
    """Default to now; treat naive timestamps as UTC."""
    if dt is None:
        return now_utc()
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def iso(dt: datetime) -> str:
    return dt.isoformat()


def parse(s: str) -> datetime:
    return datetime.fromisoformat(s)


def month_of(dt: datetime) -> str:
    return dt.astimezone(BUSINESS_TZ).strftime("%Y-%m")


def add_months(dt: datetime, n: int) -> datetime:
    """Calendar-aware: 31 Jan + 1 month = 28/29 Feb."""
    y, m = divmod(dt.month - 1 + n, 12)
    year, month = dt.year + y, m + 1
    day = min(dt.day, calendar.monthrange(year, month)[1])
    return dt.replace(year=year, month=month, day=day)


def rands(cents: int) -> str:
    return f"R{cents / 100:,.2f}"
