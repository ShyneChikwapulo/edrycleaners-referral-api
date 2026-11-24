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
