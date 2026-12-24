"""Pins response shapes that a database change could silently alter."""
from tests.helpers import ADMIN, approve, make_amb, order, signup, statement


def test_response_types_and_formats(client):
    amb = make_amb(client, bounty_cents=10000)
    signup(client, amb["code"])
    approve(client)
    order(client, "O1", 4500, "2026-02-01T10:00:00Z")

    mine = statement(client, amb)
    assert mine["referrals"][0]["approved_at"] == "2026-01-10T09:00:00+00:00"
    assert type(mine["total_cents"]) is int
    assert [type(m["total_cents"]) for m in mine["months"]] == [int, int]

    [listed] = client.get("/v1/ambassadors", headers=ADMIN).json()
    assert (listed["active"], listed["referrals"], listed["approved"]) == (1, 1, 1)

    client.post("/v1/payouts/2026-01/close", headers=ADMIN)  # the bounty
    report = client.get("/v1/payouts", params={"month": "2026-02"}, headers=ADMIN).json()
    assert type(report["total_cents"]) is int
    assert report["ambassadors"][0]["commission_cents"] == 450
    csv = client.get("/v1/payouts", params={"month": "2026-02", "format": "csv"}, headers=ADMIN).text
    assert csv.splitlines()[1].endswith(",0.0,4.5,0.0,4.5,0.0,0.0")
