from tests.helpers import approve, ledger_total, make_amb, order, refund, signup


def setup_two_orders(client):
    amb = make_amb(client, commission_bps=1000)
    signup(client, amb["code"])
    approve(client)
    order(client, "EDC-1", 10000, "2026-02-01T10:00:00Z")  # +1000
    order(client, "EDC-2", 10000, "2026-02-02T10:00:00Z")  # +1000
    return amb


def test_full_refund_reverses_the_whole_commission(client):
    setup_two_orders(client)
    assert refund(client, "EDC-1", refunded_at="2026-02-05T10:00:00Z").json() == {
        "outcome": "reversed", "reversal_cents": -1000}
    assert ledger_total() == 1000


def test_partial_refund_reverses_proportionally(client):
    setup_two_orders(client)
    r = refund(client, "EDC-2", platform_revenue_reversed_cents=5000).json()
    assert r["reversal_cents"] == -500
    assert ledger_total() == 1500


def test_a_refund_can_never_reverse_more_than_was_paid(client):
    setup_two_orders(client)
    assert refund(client, "EDC-1", platform_revenue_reversed_cents=999999).json()["reversal_cents"] == -1000


def test_retrying_a_refund_is_a_no_op(client):
    setup_two_orders(client)
    refund(client, "EDC-1")
    assert refund(client, "EDC-1").json()["outcome"] == "duplicate"
    assert ledger_total() == 1000


def test_refund_for_unknown_order_or_partner(client):
    setup_two_orders(client)
    assert refund(client, "EDC-999").json() == {"outcome": "no_commission_to_reverse"}
    assert refund(client, "EDC-1", ref="stranger").json() == {"outcome": "not_attributed"}
