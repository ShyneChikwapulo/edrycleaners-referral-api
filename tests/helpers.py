APP = {"X-API-Key": "dev-app-key"}
ADMIN = {"X-Admin-Key": "dev-admin-key"}


def make_amb(client, **kw):
    r = client.post("/v1/ambassadors", json={"name": "Shine", **kw}, headers=ADMIN)
    assert r.status_code == 201, r.text
    return r.json()
