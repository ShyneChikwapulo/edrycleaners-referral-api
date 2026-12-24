"""Money must be right however events arrive: repeated, reordered, conflicting or simultaneous."""
from concurrent.futures import ThreadPoolExecutor

import pytest

from tests.helpers import approve, ledger_total, make_amb, order, refund, signup

# Known defects. Strict: the suite fails once these pass, so the marker has to be removed.
pytestmark = pytest.mark.xfail(strict=True, reason="needs event identity and an inbox")

AT = "2026-02-01T10:00:00Z"


def partner(client, approved=True):
    amb = make_amb(client, commission_bps=1000)
    signup(client, amb["code"])
    if approved:
        approve(client)
    return amb


def test_each_partial_refund_is_recorded(client):
    partner(client)
    order(client, "O1", 10000, AT)
    refund(client, "O1", event_id="r1", platform_revenue_reversed_cents=4000)
    refund(client, "O1", event_id="r2", platform_revenue_reversed_cents=4000)
    assert ledger_total() == 200


def test_a_redelivered_partial_refund_counts_once(client):
    partner(client)
    order(client, "O1", 10000, AT)
    for event_id in ("r1", "r2", "r1", "r2"):
        refund(client, "O1", event_id=event_id, platform_revenue_reversed_cents=4000)
    assert ledger_total() == 200


def test_a_refund_that_arrives_before_its_order_is_applied(client):
    partner(client)
    refund(client, "O1")
    order(client, "O1", 10000, AT)
    assert ledger_total() == 0


def test_an_order_that_arrives_before_the_approval_is_credited(client):
    partner(client, approved=False)
    order(client, "O1", 10000, AT)
    approve(client)
    assert ledger_total() == 1000


def test_a_conflicting_retry_is_rejected(client):
    partner(client)
    order(client, "O1", 10000, AT)
    assert order(client, "O1", 90000, AT).status_code == 409
    assert ledger_total() == 1000


def test_simultaneous_signups_do_not_crash(client):
    code = make_amb(client)["code"]
    with ThreadPoolExecutor(8) as pool:
        for i in range(20):
            replies = list(pool.map(lambda _: signup(client, code, ref=f"p{i}"), range(8)))
            assert {r.status_code for r in replies} == {200}


def test_simultaneous_approvals_approve_once(client):
    code = make_amb(client)["code"]
    with ThreadPoolExecutor(8) as pool:
        for i in range(20):
            signup(client, code, ref=f"p{i}")
            replies = list(pool.map(lambda _: approve(client, ref=f"p{i}"), range(8)))
            assert [r.json()["outcome"] for r in replies].count("approved") == 1


def test_refunds_never_exceed_the_order(client):
    partner(client)
    order(client, "O1", 10000, AT)
    refund(client, "O1", event_id="r1", platform_revenue_reversed_cents=9000)
    refund(client, "O1", event_id="r2", platform_revenue_reversed_cents=9000)
    assert ledger_total() == 0


def test_reversals_round_on_the_cumulative_refund(client):
    partner(client)
    order(client, "O1", 1999, AT)
    refund(client, "O1", event_id="r1", platform_revenue_reversed_cents=5)
    refund(client, "O1", event_id="r2", platform_revenue_reversed_cents=5)
    assert ledger_total() == 198


def test_an_event_id_cannot_be_reused_for_another_partner(client):
    amb = partner(client)
    signup(client, amb["code"], ref="other")
    approve(client, ref="other")
    order(client, "O1", 10000, AT)
    refund(client, "O1", event_id="r1")
    assert refund(client, "O1", ref="other", event_id="r1").status_code == 409
