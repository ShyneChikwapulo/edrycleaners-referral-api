APP = {"X-API-Key": "dev-app-key"}
ADMIN = {"X-Admin-Key": "dev-admin-key"}


def make_amb(client, **kw):
    r = client.post("/v1/ambassadors", json={"name": "Shine", **kw}, headers=ADMIN)
    assert r.status_code == 201, r.text
    return r.json()


def signup(client, code, ref="prov-1", rtype="provider", name=None):
    body = {"code": code, "referee_type": rtype, "referee_ref": ref}
    if name:
        body["referee_name"] = name
    return client.post("/v1/referrals", json=body, headers=APP)


def approve(client, ref="prov-1", rtype="provider", at="2026-01-10T09:00:00Z"):
    body = {"referee_type": rtype, "referee_ref": ref}
    if at:
        body["approved_at"] = at
    return client.post("/v1/events/approved", json=body, headers=APP)


def ledger_rows():
    """Read the ledger straight from the test database."""
    from app import db

    conn = db.connect()
    try:
        return [dict(r) for r in conn.execute("SELECT * FROM ledger ORDER BY id")]
    finally:
        conn.close()


def ledger_total():
    return sum(r["amount_cents"] for r in ledger_rows())


def order(client, order_ref, revenue, at, ref="prov-1", rtype="provider"):
    return client.post(
        "/v1/events/order-completed",
        json={"referee_type": rtype, "referee_ref": ref, "order_ref": order_ref,
              "platform_revenue_cents": revenue, "completed_at": at},
        headers=APP,
    )


def refund(client, order_ref, ref="prov-1", rtype="provider", **extra):
    body = {"referee_type": rtype, "referee_ref": ref, "order_ref": order_ref, **extra}
    return client.post("/v1/events/order-refunded", json=body, headers=APP)


def statement(client, amb, **params):
    r = client.get("/v1/me/statement", params=params, headers={"X-Ambassador-Token": amb["dashboard_token"]})
    assert r.status_code == 200, r.text
    return r.json()
