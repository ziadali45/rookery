from datetime import date

from helpers_partnerships import make_protocol
from rookery.protocol_reports import protocols_by_status, protocols_due_for_review
from rookery.store import Store


def test_protocols_due_for_review(store: Store) -> None:
    make_protocol(store)
    assert protocols_due_for_review(store, as_of=date(2026, 6, 1)) == []
    rows = protocols_due_for_review(store, as_of=date(2026, 12, 16), within_days=60)
    assert [(row.version, row.days_remaining) for row in rows] == [(1, 30)]
    make_protocol(store, agreed_on=date(2026, 12, 20), review_due_on=date(2027, 12, 20))
    assert protocols_due_for_review(store, as_of=date(2026, 12, 21), within_days=60) == []
    by_status = {row.status: row.protocols for row in protocols_by_status(store)}
    assert by_status == {"current": 1, "superseded": 1}
