"""Cancellation promotes the waitlist; check-in is confirmed only."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from helpers_clinical import invoke
from rookery.errors import StateTransitionError
from rookery.events import book_event, cancel_booking, check_in_booking, create_event
from rookery.store import Store

BOOK = {
    "actor": "ada",
    "event_slug": "open-day",
    "name": "Mina Guest",
    "email": "mina@example.org",
    "seats": 2,
}


def _seeded(store: Store) -> tuple[object, object]:
    create_event(
        store,
        actor="ada",
        title="Open Day",
        starts_at=datetime(2027, 1, 10, tzinfo=timezone.utc),
        capacity=3,
    )
    first = invoke(book_event, store, BOOK, {})
    second = invoke(book_event, store, BOOK, {"name": "Omar Guest", "email": "omar@example.org"})
    return first, second


def test_cancel_promotes_waitlist(store: Store) -> None:
    first, second = _seeded(store)
    cancel_booking(store, actor="ada", booking_id=first.id)  # type: ignore[attr-defined]
    checked = check_in_booking(store, actor="ada", booking_id=second.id)  # type: ignore[attr-defined]
    assert checked.status == "confirmed"
    assert checked.checked_in == 1


def test_check_in_refusals(store: Store) -> None:
    first, second = _seeded(store)
    with pytest.raises(StateTransitionError):
        check_in_booking(store, actor="ada", booking_id=second.id)  # type: ignore[attr-defined]
    check_in_booking(store, actor="ada", booking_id=first.id)  # type: ignore[attr-defined]
    with pytest.raises(StateTransitionError):
        check_in_booking(store, actor="ada", booking_id=first.id)  # type: ignore[attr-defined]
