"""Cancellation promotes the waitlist; check-in is confirmed only."""

from __future__ import annotations

import pytest

from helpers_community import event_bookings
from rookery.errors import StateTransitionError
from rookery.events import cancel_booking, check_in_booking
from rookery.store import Store


def test_cancel_promotes_waitlist(store: Store) -> None:
    first, second = event_bookings(store)
    cancel_booking(store, actor="ada", booking_id=first.id)  # type: ignore[attr-defined]
    checked = check_in_booking(store, actor="ada", booking_id=second.id)  # type: ignore[attr-defined]
    assert checked.status == "confirmed"
    assert checked.checked_in == 1


def test_check_in_refusals(store: Store) -> None:
    first, second = event_bookings(store)
    with pytest.raises(StateTransitionError):
        check_in_booking(store, actor="ada", booking_id=second.id)  # type: ignore[attr-defined]
    check_in_booking(store, actor="ada", booking_id=first.id)  # type: ignore[attr-defined]
    with pytest.raises(StateTransitionError):
        check_in_booking(store, actor="ada", booking_id=first.id)  # type: ignore[attr-defined]
