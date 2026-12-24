"""Closing a month: every ledger cent is paid exactly once, or carried forward."""
from concurrent.futures import ThreadPoolExecutor

import pytest

from tests.helpers import ADMIN, approve, ledger_total, make_amb, order, refund, signup

# Not built yet. Strict: the suite fails once these pass, so the marker has to be removed.
pytestmark = pytest.mark.xfail(strict=True, reason="needs payout runs")


@pytest.fixture()
def partner(client):
    signup(client, make_amb(client, commission_bps=1000)["code"])
    approve(client)
    return client


def close(client, month):
    return client.post(f"/v1/payouts/{month}/close", headers=ADMIN)


def report(client, month):
    return client.get("/v1/payouts", params={"month": month}, headers=ADMIN).json()


def test_months_follow_south_african_time(partner):
    order(partner, "O1", 10000, "2026-01-31T22:30:00Z")  # 00:30 on 1 February in Johannesburg
    assert report(partner, "2026-02")["total_cents"] == 1000


def test_a_late_entry_is_paid_in_the_next_run(partner):
    order(partner, "O1", 10000, "2026-02-10T10:00:00Z")
    assert close(partner, "2026-02").json()["total_cents"] == 1000
    order(partner, "O2", 5000, "2026-02-11T10:00:00Z")  # arrives after February was closed
    assert report(partner, "2026-02")["total_cents"] == 1000
    assert close(partner, "2026-03").json()["total_cents"] == 500


def test_a_negative_balance_is_carried_forward(partner):
    order(partner, "O1", 10000, "2026-02-10T10:00:00Z")
    close(partner, "2026-02")
    refund(partner, "O1", refunded_at="2026-03-05T10:00:00Z")
    march = close(partner, "2026-03").json()
    assert (march["total_cents"], march["ambassadors"][0]["carried_out_cents"]) == (0, -1000)
    order(partner, "O2", 30000, "2026-04-10T10:00:00Z")
    april = close(partner, "2026-04").json()
    assert (april["total_cents"], april["ambassadors"][0]["carried_in_cents"]) == (2000, -1000)


def test_payments_reconcile_with_the_ledger(partner):
    for n, month in enumerate(("02", "03", "04")):
        order(partner, f"O{n}", 10000 + n, f"2026-{month}-10T10:00:00Z")
    refund(partner, "O0", refunded_at="2026-03-12T10:00:00Z", platform_revenue_reversed_cents=4000)
    runs = [close(partner, f"2026-{m}").json() for m in ("02", "03", "04")]
    assert sum(r["total_cents"] for r in runs) == ledger_total()


def test_closing_twice_changes_nothing(partner):
    order(partner, "O1", 10000, "2026-02-10T10:00:00Z")
    first = close(partner, "2026-02")
    assert (first.status_code, close(partner, "2026-02").json()) == (200, first.json())


def test_simultaneous_closes_create_one_run(partner):
    order(partner, "O1", 10000, "2026-02-10T10:00:00Z")
    with ThreadPoolExecutor(8) as pool:
        replies = list(pool.map(lambda _: close(partner, "2026-02"), range(8)))
    assert [(r.status_code, r.json()["total_cents"]) for r in replies] == [(200, 1000)] * 8


def test_an_unfinished_month_cannot_be_closed(partner):
    assert close(partner, "2099-01").status_code == 409


def test_months_close_in_order(partner):
    close(partner, "2026-03")
    assert close(partner, "2026-02").status_code == 409
