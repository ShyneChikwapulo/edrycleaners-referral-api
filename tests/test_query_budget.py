"""Each statement is a network round trip, so the busiest event has a fixed budget."""
import psycopg

from tests.helpers import approve, make_amb, order, signup


def test_an_order_event_stays_within_five_statements(client, monkeypatch):
    signup(client, make_amb(client)["code"])
    approve(client)
    statements = []
    real = psycopg.Connection.execute

    def counting(self, query, *args, **kwargs):
        statements.append(query)
        return real(self, query, *args, **kwargs)

    monkeypatch.setattr(psycopg.Connection, "execute", counting)
    assert order(client, "O1", 10000, "2026-02-01T10:00:00Z").json()["outcome"] == "credited"
    assert len(statements) <= 5, f"{len(statements)} statements"
