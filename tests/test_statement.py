from tests.helpers import approve, make_amb, order, signup, statement


def test_statement_requires_a_valid_token(client):
    assert client.get("/v1/me/statement").status_code == 401
    assert client.get("/v1/me/statement", headers={"X-Ambassador-Token": "wrong"}).status_code == 401


def test_statement_shows_terms_referrals_and_earnings(client):
    amb = make_amb(client, bounty_cents=10000, commission_bps=1000)
    signup(client, amb["code"], name="Randburg Express Cleaners")
    approve(client, at="2026-02-03T09:00:00Z")
    order(client, "EDC-1", 4500, "2026-02-10T10:00:00Z")
    s = statement(client, amb)
    assert s["ambassador"] == {"name": "Shine", "code": amb["code"]}
    assert s["terms"] == {"commission_pct": 10.0, "window_months": 12, "bounty": "R100.00"}
    assert s["referrals"][0]["referee_name"] == "Randburg Express Cleaners"
    assert s["referrals"][0]["status"] == "approved"
    assert s["months"][0]["month"] == "2026-02" and s["total"] == "R104.50"


def test_month_filter(client):
    amb = make_amb(client, commission_bps=1000)
    signup(client, amb["code"])
    approve(client, at="2026-02-03T09:00:00Z")
    order(client, "A", 10000, "2026-02-10T10:00:00Z")
    order(client, "B", 10000, "2026-03-10T10:00:00Z")
    assert statement(client, amb)["total_cents"] == 2000
    assert statement(client, amb, month="2026-03")["total_cents"] == 1000


def test_ambassadors_only_see_their_own_data(client):
    a = make_amb(client)
    b = make_amb(client, name="Other")
    signup(client, a["code"], name="Mine")
    assert statement(client, a)["referrals"][0]["referee_name"] == "Mine"
    assert statement(client, b)["referrals"] == []
