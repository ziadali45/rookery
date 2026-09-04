"""Foster placements: eligibility, home check, and capacity."""

from __future__ import annotations

from datetime import date

import pytest

from helpers import foster_store, make_checked_carer, make_in_care_patient, make_patient
from rookery.errors import ConflictError, InvalidInputError, StateTransitionError
from rookery.foster_carers import change_carer_status, create_carer
from rookery.foster_placements import (
    FosterPlacement,
    end_placement,
    list_placements,
    place_patient,
)
from rookery.store import Store

START = date(2026, 12, 28)


def place(store: Store, *, patient: str = "kite-001", carer: str = "mina-hart") -> FosterPlacement:
    return place_patient(
        store,
        actor="ada",
        patient_code=patient,
        carer_slug=carer,
        starts_on=START,
        allowance_cents_per_day=450,
    )


def test_place_in_care_patient_with_checked_carer(store: Store) -> None:
    foster_store(store)
    placement = place(store)
    assert placement.status == "active"
    assert placement.patient_code == "kite-001"
    assert placement.allowance_cents(date(2026, 12, 30)) == 3 * 450
    assert [row.id for row in list_placements(store, status="active")] == [placement.id]
    with pytest.raises(ConflictError, match="already has an active placement"):
        place(store)


def test_placement_refuses_unchecked_or_inactive_carer(store: Store) -> None:
    foster_store(store)
    create_carer(store, actor="ada", name="Un Checked", capacity=2)
    with pytest.raises(ConflictError, match="home check is pending"):
        place(store, carer="un-checked")
    change_carer_status(store, actor="ada", slug="mina-hart", new_status="paused")
    with pytest.raises(ConflictError, match="not active"):
        place(store)


def test_placement_refuses_expired_check_and_capacity(store: Store) -> None:
    foster_store(store)
    with pytest.raises(ConflictError, match="home check is expired"):
        place_patient(
            store,
            actor="ada",
            patient_code="kite-001",
            carer_slug="mina-hart",
            starts_on=date(2027, 6, 1),
            allowance_cents_per_day=450,
        )
    make_checked_carer(store, name="Solo Home", capacity=1)
    place(store, carer="solo-home")
    make_in_care_patient(store, code="kite-002")
    with pytest.raises(ConflictError, match="at capacity 1"):
        place(store, patient="kite-002", carer="solo-home")


def test_placement_refuses_patient_not_in_care(store: Store) -> None:
    foster_store(store)
    make_patient(store, code="kite-009")
    with pytest.raises(ConflictError, match="only in-care"):
        place(store, patient="kite-009")


def test_end_placement_records_reason_and_closes_allowance(store: Store) -> None:
    foster_store(store)
    placement = place(store)
    ended = end_placement(
        store,
        actor="ada",
        placement_id=placement.id,
        ends_on=date(2027, 1, 6),
        outcome="returned",
        reason="returned",
    )
    assert ended.status == "returned"
    assert ended.return_reason == "returned"
    assert ended.allowance_cents(date(2027, 2, 1)) == 10 * 450
    with pytest.raises(StateTransitionError, match="already returned"):
        end_placement(
            store,
            actor="ada",
            placement_id=placement.id,
            ends_on=date(2027, 1, 7),
            outcome="completed",
            reason="adopted",
        )
    # A returned patient can be placed again with another carer.
    make_checked_carer(store, name="Jonas Reid", capacity=1)
    again = place(store, carer="jonas-reid")
    assert again.status == "active"
    with pytest.raises(InvalidInputError, match="before its start"):
        end_placement(
            store,
            actor="ada",
            placement_id=again.id,
            ends_on=date(2026, 12, 27),
            outcome="completed",
            reason="adopted",
        )
