from tests.helpers import ADMIN, APP, make_amb


def test_health(client):
    assert client.get("/health").json() == {"ok": True}


def test_admin_endpoints_require_the_admin_key(client):
    assert client.post("/v1/ambassadors", json={"name": "x"}).status_code == 401
    assert client.post("/v1/ambassadors", json={"name": "x"}, headers=APP).status_code == 401
    assert client.get("/v1/ambassadors").status_code == 401


def test_create_ambassador_uses_default_terms(client):
    amb = make_amb(client)
    assert amb["code"].startswith("SHINE-") and len(amb["code"]) == 10
    assert (amb["commission_bps"], amb["window_months"], amb["bounty_cents"]) == (1000, 12, 0)
    assert len(amb["dashboard_token"]) >= 20


def test_create_ambassador_with_custom_terms(client):
    amb = make_amb(client, commission_bps=500, window_months=6, bounty_cents=10000)
    assert (amb["commission_bps"], amb["window_months"], amb["bounty_cents"]) == (500, 6, 10000)


def test_defaults_come_from_environment(client, monkeypatch):
    monkeypatch.setenv("DEFAULT_COMMISSION_BPS", "250")
    assert make_amb(client)["commission_bps"] == 250


def test_commission_cannot_exceed_100_percent(client):
    r = client.post("/v1/ambassadors", json={"name": "x", "commission_bps": 10001}, headers=ADMIN)
    assert r.status_code == 422


def test_list_ambassadors(client):
    make_amb(client)
    make_amb(client, name="Other")
    rows = client.get("/v1/ambassadors", headers=ADMIN).json()
    assert [r["name"] for r in rows] == ["Shine", "Other"]
    assert rows[0]["referrals"] == 0 and rows[0]["approved"] == 0
