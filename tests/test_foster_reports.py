"""Foster reports: exact allowance, capacity, expiring checks."""

from __future__ import annotations

from datetime import date

from helpers import foster_store, make_checked_carer
from rookery.foster_placements import end_placement, place_patient
from rookery.foster_reports import allowance_by_carer, capacity_report, expiring_home_checks
from rookery.store import Store


def test_allowance_by_carer_is_exact_cents(store: Store) -> None:
    foster_store(store)
    placement = place_patient(
        store,
        actor="ada",
        patient_code="kite-001",
        carer_slug="mina-hart",
        starts_on=date(2026, 12, 28),
        allowance_cents_per_day=450,
    )
    end_placement(
        store,
        actor="ada",
        placement_id=placement.id,
        ends_on=date(2027, 1, 6),
        outcome="returned",
        reason="returned",
    )
    rows = allowance_by_carer(store, as_of=date(2027, 2, 1))
    assert len(rows) == 1
    assert rows[0].placements == 1
    assert rows[0].days == 10
    assert rows[0].allowance_cents == 4500


def test_capacity_and_expiring_reports(store: Store) -> None:
    foster_store(store)
    make_checked_carer(store, name="Jonas Reid", capacity=1)
    place_patient(
        store,
        actor="ada",
        patient_code="kite-001",
        carer_slug="mina-hart",
        starts_on=date(2026, 12, 28),
        allowance_cents_per_day=450,
    )
    rows = {row.carer_slug: row for row in capacity_report(store, as_of=date(2026, 12, 28))}
    assert rows["mina-hart"].active_placements == 1
    assert rows["mina-hart"].free_places == 1
    assert rows["mina-hart"].home_check_state == "valid"
    assert rows["jonas-reid"].free_places == 1
    expiring = expiring_home_checks(store, as_of=date(2027, 5, 15), within_days=30)
    assert [row.carer_slug for row in expiring] == ["jonas-reid", "mina-hart"]
    assert expiring_home_checks(store, as_of=date(2026, 12, 28), within_days=30) == []
