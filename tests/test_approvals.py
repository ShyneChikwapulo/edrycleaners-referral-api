from tests.helpers import approve, ledger_rows, ledger_total, make_amb, signup


def test_bounty_is_paid_exactly_once(client):
    amb = make_amb(client, bounty_cents=10000)
    signup(client, amb["code"])
    assert approve(client).json() == {"outcome": "approved", "bounty_cents": 10000}
    assert approve(client).json() == {"outcome": "duplicate"}
    assert ledger_total() == 10000
    assert ledger_rows()[0]["payout_month"] == "2026-01"


def test_no_bounty_row_when_bounty_is_zero(client):
    amb = make_amb(client)
    signup(client, amb["code"])
    assert approve(client).json()["outcome"] == "approved"
    assert ledger_rows() == []


def test_approving_an_unreferred_partner_is_ignored(client):
    assert approve(client, ref="stranger").json() == {"outcome": "not_attributed"}


def test_approved_at_defaults_to_now(client):
    amb = make_amb(client)
    signup(client, amb["code"])
    assert approve(client, at=None).json()["outcome"] == "approved"
    refs = client.get("/v1/ambassadors", headers={"X-Admin-Key": "dev-admin-key"}).json()
    assert refs[0]["approved"] == 1


def test_approval_requires_the_app_key(client):
    r = client.post("/v1/events/approved", json={"referee_type": "provider", "referee_ref": "x"})
    assert r.status_code == 401
