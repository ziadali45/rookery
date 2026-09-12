"""Events: capacity confirms, overflow waitlists whole."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from helpers_clinical import invoke
from rookery.errors import ConflictError
from rookery.events import book_event, create_event, list_bookings
from rookery.store import Store

STARTS = datetime(2027, 1, 10, 10, 0, tzinfo=timezone.utc)
BOOK = {
    "actor": "ada",
    "event_slug": "open-day",
    "name": "Mina Guest",
    "email": "mina@example.org",
    "seats": 2,
}


def _seeded(store: Store) -> Store:
    create_event(store, actor="ada", title="Open Day", starts_at=STARTS, capacity=3)
    return store


def test_booking_capacity_and_waitlist(store: Store) -> None:
    _seeded(store)
    first = invoke(book_event, store, BOOK, {})
    second = invoke(book_event, store, BOOK, {"name": "Omar Guest", "email": "omar@example.org"})
    assert first.status == "confirmed"  # type: ignore[attr-defined]
    assert second.status == "waitlisted"  # type: ignore[attr-defined]
    assert [row.status for row in list_bookings(store, "open-day")] == ["confirmed", "waitlisted"]


def test_duplicate_booking_refused(store: Store) -> None:
    _seeded(store)
    invoke(book_event, store, BOOK, {})
    with pytest.raises(ConflictError):
        invoke(book_event, store, BOOK, {"seats": 1})
