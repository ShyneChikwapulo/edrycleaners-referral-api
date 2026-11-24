import json

import pytest

from app.signing import sign
from tests.helpers import APP, make_amb

SECRET = "s3cret"


def post(client, path, payload, signature=None):
    headers = {**APP, "Content-Type": "application/json"}
    if signature:
        headers["X-Signature"] = signature
    return client.post(path, content=json.dumps(payload).encode(), headers=headers)


def attribution(amb):
    return {"code": amb["code"], "referee_type": "provider", "referee_ref": "p1"}


def test_unsigned_requests_are_accepted_when_no_secret_is_configured(client):
    amb = make_amb(client)
    assert post(client, "/v1/referrals", attribution(amb)).status_code == 200


def test_signature_is_required_once_a_secret_is_set(client, monkeypatch):
    monkeypatch.setenv("WEBHOOK_SECRET", SECRET)
    amb = make_amb(client)
    payload = attribution(amb)
    body = json.dumps(payload).encode()
    assert post(client, "/v1/referrals", payload).status_code == 401
    assert post(client, "/v1/referrals", payload, "sha256=deadbeef").status_code == 401
    assert post(client, "/v1/referrals", payload, sign("wrong-secret", body)).status_code == 401
    assert post(client, "/v1/referrals", payload, sign(SECRET, body)).status_code == 200


def test_a_signature_for_a_different_body_is_rejected(client, monkeypatch):
    monkeypatch.setenv("WEBHOOK_SECRET", SECRET)
    amb = make_amb(client)
    signed_for_other_body = sign(SECRET, json.dumps({"something": "else"}).encode())
    assert post(client, "/v1/referrals", attribution(amb), signed_for_other_body).status_code == 401


@pytest.mark.parametrize("path", ["/v1/events/approved", "/v1/events/order-completed", "/v1/events/order-refunded"])
def test_every_event_endpoint_is_protected(client, monkeypatch, path):
    monkeypatch.setenv("WEBHOOK_SECRET", SECRET)
    payload = {"referee_type": "provider", "referee_ref": "p1", "order_ref": "O1", "platform_revenue_cents": 100}
    assert post(client, path, payload).status_code == 401
    assert post(client, path, payload, sign(SECRET, json.dumps(payload).encode())).status_code == 200


def test_reads_and_admin_calls_do_not_need_a_signature(client, monkeypatch):
    monkeypatch.setenv("WEBHOOK_SECRET", SECRET)
    amb = make_amb(client)  # admin endpoint, admin key only
    assert client.get(f"/v1/codes/{amb['code']}", headers=APP).status_code == 200
