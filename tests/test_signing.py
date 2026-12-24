import json
import time

import pytest

from app.signing import sign
from tests.helpers import APP, approve, ledger_total, make_amb, signup

SECRET = "s3cret"
ORDER = {"referee_type": "provider", "referee_ref": "p1", "order_ref": "O1", "platform_revenue_cents": 10000}


def signed(path, body, secret=SECRET, age=0):
    timestamp = str(int(time.time()) - age)
    return {"X-Timestamp": timestamp, "X-Signature": sign(secret, "POST", path, timestamp, body)}


def post(client, path, payload, extra=None):
    headers = {**APP, "Content-Type": "application/json", **(extra or {})}
    return client.post(path, content=json.dumps(payload).encode(), headers=headers)


@pytest.fixture()
def secured(client, monkeypatch):
    amb = make_amb(client, commission_bps=1000)
    signup(client, amb["code"], ref="p1")
    approve(client, ref="p1")
    monkeypatch.setenv("WEBHOOK_SECRET", SECRET)
    return client


def test_unsigned_requests_are_accepted_when_no_secret_is_configured(client):
    assert post(client, "/v1/events/order-completed", ORDER).status_code == 200


@pytest.mark.parametrize("path", ["/v1/events/approved", "/v1/events/order-completed", "/v1/events/order-refunded"])
def test_every_event_endpoint_is_protected(secured, path):
    assert post(secured, path, ORDER).status_code == 401
    assert post(secured, path, ORDER, signed(path, json.dumps(ORDER).encode())).status_code == 200


def test_wrong_secret_or_body_is_rejected(secured):
    path = "/v1/events/order-completed"
    body = json.dumps(ORDER).encode()
    assert post(secured, path, ORDER, signed(path, body, secret="wrong")).status_code == 401
    assert post(secured, path, ORDER, signed(path, b"{}")).status_code == 401


def test_a_captured_request_cannot_be_replayed_to_another_endpoint(secured):
    headers = signed("/v1/events/order-completed", json.dumps(ORDER).encode())
    assert post(secured, "/v1/events/order-completed", ORDER, headers).status_code == 200
    assert post(secured, "/v1/events/order-refunded", ORDER, headers).status_code == 401
    assert ledger_total() == 1000


@pytest.mark.parametrize("age", [301, -301])
def test_a_stale_or_future_request_is_rejected(secured, age):
    path = "/v1/events/order-completed"
    headers = signed(path, json.dumps(ORDER).encode(), age=age)
    assert post(secured, path, ORDER, headers).status_code == 401


@pytest.mark.parametrize("timestamp", [None, "", "soon", b"\xb2", "9" * 5000])
def test_a_bad_timestamp_is_rejected(secured, timestamp):
    path = "/v1/events/order-completed"
    headers = signed(path, json.dumps(ORDER).encode())
    del headers["X-Timestamp"]
    if timestamp is not None:
        headers["X-Timestamp"] = timestamp
    assert post(secured, path, ORDER, headers).status_code == 401


def test_reads_and_admin_calls_do_not_need_a_signature(client, monkeypatch):
    monkeypatch.setenv("WEBHOOK_SECRET", SECRET)
    amb = make_amb(client)  # admin endpoint, admin key only
    assert client.get(f"/v1/codes/{amb['code']}", headers=APP).status_code == 200
