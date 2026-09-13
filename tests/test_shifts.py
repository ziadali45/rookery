from datetime import datetime, timezone

import pytest

from helpers import make_person
from rookery.errors import (
    ConflictError,
    InvalidInputError,
    NotFoundError,
    StateTransitionError,
)
from rookery.people import change_person_status
from rookery.shifts import Shift, cancel_shift, get_shift, list_shifts, schedule_shift
from rookery.store import Store

START = datetime(2026, 12, 22, 8, tzinfo=timezone.utc)
END = datetime(2026, 12, 22, 16, tzinfo=timezone.utc)


def schedule(
    store: Store,
    *,
    role: str = "vet",
    starts_at: datetime = START,
    ends_at: datetime = END,
) -> Shift:
    return schedule_shift(
        store,
        actor="ada",
        person_slug="vera-vet",
        role=role,
        starts_at=starts_at,
        ends_at=ends_at,
    )


def test_schedule_and_get_shift(store: Store) -> None:
    make_person(store)
    shift = schedule(store)
    assert shift.id == 1
    assert get_shift(store, 1).person_slug == "vera-vet"
    assert get_shift(store, 1).starts_at == "2026-12-22T08:00:00Z"


def test_missing_shift_and_person(store: Store) -> None:
    with pytest.raises(NotFoundError):
        get_shift(store, 99)
    with pytest.raises(NotFoundError):
        schedule(store)


def test_overlap_conflicts_but_touching_shifts_are_allowed(store: Store) -> None:
    make_person(store)
    schedule(store)
    with pytest.raises(ConflictError):
        schedule(store, starts_at=datetime(2026, 12, 22, 15, tzinfo=timezone.utc))
    evening = schedule(
        store,
        starts_at=END,
        ends_at=datetime(2026, 12, 22, 20, tzinfo=timezone.utc),
    )
    assert evening.id == 2


def test_invalid_windows_and_role_refused(store: Store) -> None:
    make_person(store)
    with pytest.raises(InvalidInputError):
        schedule(store, ends_at=START)
    with pytest.raises(InvalidInputError):
        schedule(store, ends_at=datetime(2026, 12, 23, 1, tzinfo=timezone.utc))
    with pytest.raises(InvalidInputError):
        schedule(store, role="manager")


def test_inactive_person_cannot_take_shift(store: Store) -> None:
    make_person(store)
    change_person_status(store, actor="ada", slug="vera-vet", new_status="on-leave")
    with pytest.raises(ConflictError):
        schedule(store)


def test_list_shifts_filters(store: Store) -> None:
    make_person(store)
    schedule(store)
    schedule(
        store,
        starts_at=datetime(2026, 12, 23, 8, tzinfo=timezone.utc),
        ends_at=datetime(2026, 12, 23, 12, tzinfo=timezone.utc),
    )
    assert [s.id for s in list_shifts(store)] == [1, 2]
    assert [s.id for s in list_shifts(store, on_date="2026-12-23")] == [2]
    assert list_shifts(store, person_slug="nobody") == []
    assert [s.id for s in list_shifts(store, status="scheduled")] == [1, 2]
    with pytest.raises(InvalidInputError):
        list_shifts(store, on_date="23-12-2026")
    with pytest.raises(InvalidInputError):
        list_shifts(store, status="done")


def test_cancel_shift_frees_window_and_requires_reason(store: Store) -> None:
    make_person(store)
    schedule(store)
    with pytest.raises(InvalidInputError):
        cancel_shift(store, actor="ada", shift_id=1, reason="  ")
    cancelled = cancel_shift(store, actor="ada", shift_id=1, reason="Sick leave")
    assert cancelled.status == "cancelled"
    assert cancelled.cancel_reason == "Sick leave"
    with pytest.raises(StateTransitionError):
        cancel_shift(store, actor="ada", shift_id=1, reason="Again")
    assert schedule(store).id == 2
    with pytest.raises(NotFoundError):
        cancel_shift(store, actor="ada", shift_id=99, reason="Ghost")
