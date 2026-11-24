from tests.helpers import ADMIN, APP, make_amb, signup


def test_app_endpoints_require_the_app_key(client):
    assert client.post("/v1/referrals", json={}).status_code == 401
    assert client.post("/v1/referrals", json={}, headers=ADMIN).status_code == 401  # admin key is not an app key
    assert client.get("/v1/codes/ANY").status_code == 401


def test_code_validation(client):
    amb = make_amb(client)
    assert client.get(f"/v1/codes/{amb['code']}", headers=APP).json() == {"valid": True, "ambassador_name": "Shine"}
    assert client.get("/v1/codes/NOPE-0000", headers=APP).status_code == 404


def test_unknown_code_cannot_be_attributed(client):
    assert signup(client, "NOPE-0000").status_code == 404


def test_code_is_case_insensitive_and_trimmed(client):
    amb = make_amb(client)
    assert signup(client, f"  {amb['code'].lower()} ").json()["attributed"] is True


def test_attribution_is_idempotent_for_the_same_ambassador(client):
    amb = make_amb(client)
    first = signup(client, amb["code"]).json()
    again = signup(client, amb["code"]).json()
    assert first["already_attributed"] is False
    assert again == {"attributed": True, "already_attributed": True,
                     "referral_id": first["referral_id"], "status": "signed_up"}


def test_first_touch_wins(client):
    a = make_amb(client)
    b = make_amb(client, name="Other")
    signup(client, a["code"])
    second = signup(client, b["code"]).json()
    assert second["already_attributed"] is True and second["attributed"] is False


def test_driver_and_provider_ids_do_not_collide(client):
    amb = make_amb(client)
    assert signup(client, amb["code"], ref="42", rtype="provider").json()["already_attributed"] is False
    assert signup(client, amb["code"], ref="42", rtype="driver").json()["already_attributed"] is False


def test_invalid_referee_type_is_rejected(client):
    amb = make_amb(client)
    assert signup(client, amb["code"], rtype="customer").status_code == 422
