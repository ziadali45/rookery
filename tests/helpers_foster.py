"""Foster seeds: a checked carer and an in-care patient."""

from __future__ import annotations

from datetime import date, datetime, timezone

from helpers_seed import make_patient, make_species
from rookery.foster_carers import FosterCarer, create_carer, record_home_check
from rookery.foster_placements import FosterPlacement, place_patient
from rookery.patients import Patient, transition_patient
from rookery.species import list_species
from rookery.store import Store

ADMITTED = datetime(2026, 12, 20, 9, 0, tzinfo=timezone.utc)


def make_checked_carer(store: Store, *, name: str = "Mina Hart", capacity: int = 2) -> FosterCarer:
    carer = create_carer(store, actor="ada", name=name, capacity=capacity)
    return record_home_check(
        store,
        actor="ada",
        slug=carer.slug,
        outcome="passed",
        checked_on=date(2026, 12, 1),
        expires_on=date(2027, 6, 1),
    )


def make_in_care_patient(store: Store, *, code: str = "kite-001") -> Patient:
    if not list_species(store):
        make_species(store)
    make_patient(store, code=code, admitted_at=ADMITTED)
    transition_patient(store, actor="ada", code=code, new_status="stabilising")
    return transition_patient(store, actor="ada", code=code, new_status="in-care")


def foster_store(store: Store) -> Store:
    make_checked_carer(store)
    make_in_care_patient(store)
    return store


def make_placement(
    store: Store,
    *,
    patient_code: str = "kite-001",
    carer_slug: str = "mina-hart",
    starts_on: date = date(2026, 12, 28),
    allowance_cents_per_day: int = 450,
) -> FosterPlacement:
    return place_patient(
        store,
        actor="ada",
        patient_code=patient_code,
        carer_slug=carer_slug,
        starts_on=starts_on,
        allowance_cents_per_day=allowance_cents_per_day,
    )
