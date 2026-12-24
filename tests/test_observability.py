"""An operator must be able to follow one request through the logs without seeing secrets or names."""
import logging

import psycopg
import pytest

from app import db
from tests.helpers import APP, approve, make_amb, order, signup


@pytest.fixture()
def logs(client):
    records = []
    handler = logging.Handler()
    handler.emit = lambda record: records.append({"message": record.getMessage(), **getattr(record, "fields", {})})
    logger = logging.getLogger("referral")
    logger.addHandler(handler)
    yield records
    logger.removeHandler(handler)


def test_every_response_has_a_request_id(client):
    assert len(client.get("/health").headers["x-request-id"]) == 32
    assert client.get("/health", headers={"X-Request-ID": "edry-42"}).headers["x-request-id"] == "edry-42"
    assert client.get("/health", headers={"X-Request-ID": "bad id!"}).headers["x-request-id"] != "bad id!"


def test_request_and_event_lines_share_the_request_id(client, logs):
    signup(client, make_amb(client)["code"])
    approve(client)
    logs.clear()
    reply = order(client, "O1", 10000, "2026-02-01T10:00:00Z")
    event, request = logs
    assert (event["message"], event["kind"], event["outcome"]) == ("event", "order_completed", "credited")
    assert (request["route"], request["status"]) == ("/v1/events/order-completed", 200)
    assert event["request_id"] == request["request_id"] == reply.headers["x-request-id"]


def test_a_rejected_event_says_why(client, logs):
    signup(client, make_amb(client)["code"])
    approve(client)
    order(client, "O1", 10000, "2026-02-01T10:00:00Z")
    logs.clear()
    order(client, "O1", 90000, "2026-02-01T10:00:00Z")
    assert (logs[0]["outcome"], logs[0]["reason"]) == ("rejected", "order_ref was already reported with different revenue")


def test_logs_hold_no_codes_keys_or_names(client, logs):
    amb = make_amb(client)
    signup(client, amb["code"], name="Randburg Express")
    client.get(f"/v1/codes/{amb['code']}", headers=APP)
    text = str(logs)
    assert "/v1/codes/{code}" in text
    for private in (amb["code"], amb["dashboard_token"], "Randburg", "dev-app-key", "dev-admin-key"):
        assert private not in text


def test_ready_reports_the_database(client, monkeypatch):
    assert client.get("/ready").json() == {"ready": True}

    def down(*args, **kwargs):
        raise psycopg.OperationalError("down")

    monkeypatch.setattr(db._pool, "connection", down)
    reply = client.get("/ready")
    assert (reply.status_code, reply.json()) == (503, {"ready": False})
    assert client.get("/health").status_code == 200  # still alive, just not ready
