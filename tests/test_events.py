"""Events: capacity confirms, overflow waitlists whole."""

from __future__ import annotations

import pytest

from helpers_clinical import invoke
from helpers_community import BOOK, event_bookings
from rookery.errors import ConflictError
from rookery.events import book_event, list_bookings
from rookery.store import Store


def test_booking_capacity_and_waitlist(store: Store) -> None:
    first, second = event_bookings(store)
    assert first.status == "confirmed"  # type: ignore[attr-defined]
    assert second.status == "waitlisted"  # type: ignore[attr-defined]
    assert [row.status for row in list_bookings(store, "open-day")] == ["confirmed", "waitlisted"]


def test_duplicate_booking_refused(store: Store) -> None:
    event_bookings(store)
    with pytest.raises(ConflictError):
        invoke(book_event, store, BOOK, {"seats": 1})
