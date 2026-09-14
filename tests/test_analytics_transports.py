from datetime import date, timedelta

from helpers import make_person
from rookery.analytics_transports import transport_summary
from rookery.store import Store
from rookery.transports import assign_transport, transition_transport
from test_intake import FOUND, NOW, make_report


def test_transport_summary(store: Store) -> None:
    make_person(store, name="Kim Keeper", email="kim@example.org", role="keeper")
    make_report(store)
    assign_transport(
        store,
        actor="ada",
        code="trip-001",
        intake_code="intake-001",
        person_slug="kim-keeper",
        pickup_at=FOUND + timedelta(hours=1),
        now=NOW,
    )
    for status in ("en-route", "arrived"):
        transition_transport(store, actor="ada", code="trip-001", new_status=status, now=NOW)
    transition_transport(
        store,
        actor="ada",
        code="trip-001",
        new_status="completed",
        dropoff_at=FOUND + timedelta(hours=3),
        now=NOW,
    )
    summary = transport_summary(store)
    assert summary.transport_count == 1
    assert summary.completion_rate_bp == 10000
    assert summary.mean_duration_minutes == 120
    assert transport_summary(store, start=date(2027, 1, 1)).transport_count == 0
