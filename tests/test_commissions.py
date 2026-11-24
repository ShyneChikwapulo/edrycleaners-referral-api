from tests.helpers import approve, ledger_total, make_amb, order, signup


def referred_and_approved(client, **terms):
    amb = make_amb(client, **terms)
    signup(client, amb["code"])
    approve(client, at="2026-01-10T09:00:00Z")
    return amb


def test_commission_is_a_share_of_platform_revenue(client):
    referred_and_approved(client, commission_bps=1000)  # 10% of E Dry's revenue
    r = order(client, "EDC-1", 4500, "2026-02-01T10:00:00Z")  # R45 platform cut -> R4.50
    assert r.json() == {"outcome": "credited", "commission_cents": 450}
    assert ledger_total() == 450


def test_commission_rounds_down_to_whole_cents(client):
    referred_and_approved(client, commission_bps=1000)
    assert order(client, "EDC-1", 1999, "2026-02-01T10:00:00Z").json()["commission_cents"] == 199


def test_retrying_an_order_event_never_pays_twice(client):
    referred_and_approved(client)
    order(client, "EDC-1", 4500, "2026-02-01T10:00:00Z")
    assert order(client, "EDC-1", 4500, "2026-02-01T10:00:00Z").json()["outcome"] == "duplicate"
    assert ledger_total() == 450


def test_commission_window_is_enforced_on_the_order_date(client):
    referred_and_approved(client, window_months=12)
    assert order(client, "A", 1000, "2027-01-10T08:00:00Z").json()["outcome"] == "credited"
    assert order(client, "B", 1000, "2027-01-10T10:00:00Z").json()["outcome"] == "outside_window"
    assert order(client, "C", 1000, "2026-01-01T10:00:00Z").json()["outcome"] == "outside_window"


def test_zero_month_window_pays_nothing_after_approval_day(client):
    referred_and_approved(client, window_months=0)
    assert order(client, "A", 1000, "2026-02-01T10:00:00Z").json()["outcome"] == "outside_window"


def test_orders_before_approval_or_from_strangers_earn_nothing(client):
    amb = make_amb(client)
    signup(client, amb["code"])
    assert order(client, "A", 1000, "2026-02-01T10:00:00Z").json()["outcome"] == "not_approved"
    assert order(client, "A", 1000, "2026-02-01T10:00:00Z", ref="stranger").json()["outcome"] == "not_attributed"
    assert ledger_total() == 0


def test_negative_revenue_is_rejected(client):
    referred_and_approved(client)
    assert order(client, "A", -5, "2026-02-01T10:00:00Z").status_code == 422
