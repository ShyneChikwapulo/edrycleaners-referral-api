from datetime import datetime, timezone

from app.util import add_months, month_of, rands, to_utc


def utc(*args):
    return datetime(*args, tzinfo=timezone.utc)


def test_add_months_clamps_to_end_of_month():
    assert add_months(utc(2026, 1, 31), 1) == utc(2026, 2, 28)
    assert add_months(utc(2028, 1, 31), 1) == utc(2028, 2, 29)  # leap year


def test_add_months_crosses_year_boundary():
    assert add_months(utc(2026, 11, 15), 3) == utc(2027, 2, 15)
    assert add_months(utc(2026, 1, 10), 12) == utc(2027, 1, 10)


def test_to_utc_treats_naive_as_utc():
    assert to_utc(datetime(2026, 1, 1, 12, 0)).tzinfo is not None


def test_month_and_money_formatting():
    assert month_of(utc(2026, 3, 9)) == "2026-03"
    assert rands(10450) == "R104.50"
