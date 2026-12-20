"""Idempotence des consommateurs : un eventId déjà traité ne produit aucune seconde écriture."""
from cloudtech_common.events import claim_event


class FakeResult:
    def __init__(self, row):
        self.row = row

    def fetchone(self):
        return self.row


class FakeConn:
    """Simule INSERT ... ON CONFLICT DO NOTHING RETURNING : première insertion ok, doublon None."""
    def __init__(self):
        self.seen = set()
        self.calls = 0

    def execute(self, sql, params):
        self.calls += 1
        event_id = params[0]
        if event_id in self.seen:
            return FakeResult(None)
        self.seen.add(event_id)
        return FakeResult({"event_id": event_id})


def test_first_delivery_is_claimed_second_is_duplicate():
    conn = FakeConn()
    event = {"eventId": "e-1", "type": "incident.created"}
    assert claim_event(conn, event) is True
    assert claim_event(conn, event) is False


def test_distinct_events_are_both_processed():
    conn = FakeConn()
    assert claim_event(conn, {"eventId": "a", "type": "x"}) is True
    assert claim_event(conn, {"eventId": "b", "type": "x"}) is True


def test_event_without_event_id_is_not_deduplicated():
    conn = FakeConn()
    assert claim_event(conn, {"type": "legacy"}) is True
    assert conn.calls == 0
