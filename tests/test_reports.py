from tests.helpers import ADMIN, APP, approve, make_amb, order, refund, signup


def seed(client):
    amb = make_amb(client, bounty_cents=10000, commission_bps=1000)
    signup(client, amb["code"])
    approve(client, at="2026-02-03T09:00:00Z")
    order(client, "EDC-1", 10000, "2026-02-10T10:00:00Z")  # +1000
    return amb


def test_payout_report_requires_admin_key(client):
    assert client.get("/v1/payouts?month=2026-02").status_code == 401
    assert client.get("/v1/payouts?month=2026-02", headers=APP).status_code == 401


def test_payout_report_json(client):
    amb = seed(client)
    body = client.get("/v1/payouts?month=2026-02", headers=ADMIN).json()
    assert body["total_cents"] == 11000 and body["total"] == "R110.00"
    row = body["ambassadors"][0]
    assert (row["code"], row["bounty_cents"], row["commission_cents"]) == (amb["code"], 10000, 1000)


def test_a_refund_after_closing_is_carried_forward(client):
    seed(client)
    refund(client, "EDC-1", refunded_at="2026-03-02T10:00:00Z")
    assert client.post("/v1/payouts/2026-02/close", headers=ADMIN).json()["total_cents"] == 11000
    march = client.get("/v1/payouts?month=2026-03", headers=ADMIN).json()
    assert (march["total_cents"], march["ambassadors"][0]["carried_out_cents"]) == (0, -1000)


def test_payout_report_csv(client):
    seed(client)
    text = client.get("/v1/payouts?month=2026-02&format=csv", headers=ADMIN).text
    assert text.splitlines()[0].startswith("ambassador,contact,code")
    assert "110.0" in text


def test_empty_month_and_bad_month(client):
    seed(client)
    client.post("/v1/payouts/2026-02/close", headers=ADMIN)
    assert client.get("/v1/payouts?month=2026-05", headers=ADMIN).json()["ambassadors"] == []
    assert client.get("/v1/payouts?month=bad", headers=ADMIN).status_code == 422
