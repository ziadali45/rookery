"""Foster check-ins: recording rules and derived overdue list."""

from __future__ import annotations

from datetime import date

import pytest

from helpers import foster_store
from rookery.errors import InvalidInputError, StateTransitionError
from rookery.foster_checkins import list_checkins, overdue_checkins, record_checkin
from rookery.foster_placements import end_placement, place_patient
from rookery.store import Store


def seeded_placement(store: Store) -> int:
    foster_store(store)
    placement = place_patient(
        store,
        actor="ada",
        patient_code="kite-001",
        carer_slug="mina-hart",
        starts_on=date(2026, 12, 28),
        allowance_cents_per_day=450,
    )
    return placement.id


def test_overdue_derives_from_start_then_last_checkin(store: Store) -> None:
    placement_id = seeded_placement(store)
    assert overdue_checkins(store, as_of=date(2027, 1, 11)) == []
    overdue = overdue_checkins(store, as_of=date(2027, 1, 13))
    assert len(overdue) == 1
    assert overdue[0].due_on == "2027-01-11"
    assert overdue[0].days_overdue == 2
    assert overdue[0].last_checked_on is None
    record_checkin(
        store, actor="ada", placement_id=placement_id, checked_on=date(2027, 1, 13), notes="settled"
    )
    assert overdue_checkins(store, as_of=date(2027, 1, 27)) == []
    again = overdue_checkins(store, as_of=date(2027, 1, 28))
    assert again[0].last_checked_on == "2027-01-13"
    assert again[0].due_on == "2027-01-27"
    assert [row.notes for row in list_checkins(store, placement_id)] == ["settled"]


def test_checkin_refuses_ended_placement_and_early_date(store: Store) -> None:
    placement_id = seeded_placement(store)
    with pytest.raises(InvalidInputError, match="before placement start"):
        record_checkin(store, actor="ada", placement_id=placement_id, checked_on=date(2026, 12, 27))
    end_placement(
        store,
        actor="ada",
        placement_id=placement_id,
        ends_on=date(2027, 1, 5),
        outcome="returned",
        reason="returned",
    )
    with pytest.raises(StateTransitionError, match="check-ins need active"):
        record_checkin(store, actor="ada", placement_id=placement_id, checked_on=date(2027, 1, 6))
    assert overdue_checkins(store, as_of=date(2027, 3, 1)) == []
