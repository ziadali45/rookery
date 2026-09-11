"""Ethics expiry queues."""

from __future__ import annotations

from datetime import date

from helpers_research import make_active_project, make_project
from rookery.research_reports import ethics_expired, ethics_expiring
from rookery.store import Store


def test_ethics_queues(store: Store) -> None:
    make_active_project(store)
    make_project(
        store,
        name="Later study",
        ethics_approved_on=date(2026, 1, 1),
        ethics_expires_on=date(2028, 1, 1),
    )
    as_of = date(2026, 12, 1)
    assert [p.slug for p in ethics_expiring(store, as_of=as_of, within_days=60)] == [
        "kite-diet-study"
    ]
    assert ethics_expired(store, as_of=as_of) == []
    assert [p.slug for p in ethics_expired(store, as_of=date(2027, 2, 1))] == ["kite-diet-study"]
