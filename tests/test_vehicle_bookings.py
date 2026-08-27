from datetime import datetime, timedelta, timezone

import pytest

from helpers import make_driver, make_person, make_vehicle
from rookery.errors import ConflictError, InvalidInputError, NotFoundError, StateTransitionError
from rookery.store import Store
from rookery.vehicle_bookings import book_vehicle, cancel_booking, list_bookings
from rookery.vehicles import change_vehicle_status

START = datetime(2026, 6, 1, 9, 0, tzinfo=timezone.utc)


def book(store: Store, **overrides: object) -> object:
    values: dict[str, object] = {
        "actor": "ada",
        "code": "book-001",
        "vehicle_slug": "rescue-van",
        "person_slug": "kim-keeper",
        "starts_at": START,
        "ends_at": START + timedelta(hours=3),
        "purpose": "release trip",
    }
    values.update(overrides)
    return book_vehicle(store, **values)  # type: ignore[arg-type]


def test_book_and_cancel(store: Store) -> None:
    make_vehicle(store)
    make_driver(store)
    booking = book(store)
    assert booking.status == "booked"  # type: ignore[attr-defined]
    with pytest.raises(ConflictError, match="overlaps"):
        book(
            store,
            code="book-002",
            starts_at=START + timedelta(hours=1),
            ends_at=START + timedelta(hours=4),
        )
    cancelled = cancel_booking(store, actor="ada", code="book-001", reason="trip postponed")
    assert cancelled.status == "cancelled"
    assert [row.code for row in list_bookings(store, status="cancelled")] == ["book-001"]
    book(store, code="book-003")


def test_booking_refusals(store: Store) -> None:
    make_vehicle(store)
    make_driver(store)
    with pytest.raises(InvalidInputError, match="ends_at"):
        book(store, ends_at=START)
    make_person(store, name="Sam Driver", email="sam@example.org", role="keeper")
    with pytest.raises(ConflictError, match="driving qualification"):
        book(store, code="book-009", person_slug="sam-driver")
    with pytest.raises(NotFoundError, match="booking"):
        cancel_booking(store, actor="ada", code="nope", reason="x")
    booking = book(store)
    cancel_booking(store, actor="ada", code=booking.code, reason="postponed")  # type: ignore[attr-defined]
    with pytest.raises(StateTransitionError, match="cancelled"):
        cancel_booking(store, actor="ada", code=booking.code, reason="again")  # type: ignore[attr-defined]
    change_vehicle_status(store, actor="ada", slug="rescue-van", new_status="maintenance")
    with pytest.raises(StateTransitionError, match="maintenance"):
        book(store, code="book-010")
