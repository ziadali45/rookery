"""Disease seeds: a condition with a declared isolation protocol."""

from __future__ import annotations

from datetime import date, datetime, timezone

from helpers_seed import make_patient, make_person, make_species
from rookery.conditions import Condition, create_condition
from rookery.diagnoses import Diagnosis, record_diagnosis
from rookery.isolations import Isolation, start_isolation
from rookery.store import Store

SEED_MOMENT = datetime(2026, 12, 28, 9, 0, tzinfo=timezone.utc)
SEED_DATE = date(2026, 12, 28)


def make_condition(
    store: Store,
    *,
    name: str = "Avian influenza",
    category: str = "viral",
    isolation_days: int = 14,
    ppe_level: str = "full",
    clearance_negatives: int = 2,
    outbreak_threshold: int = 3,
    notifiable: bool = True,
    actor: str = "ada",
) -> Condition:
    return create_condition(
        store,
        actor=actor,
        name=name,
        category=category,
        isolation_days=isolation_days,
        ppe_level=ppe_level,
        clearance_negatives=clearance_negatives,
        outbreak_threshold=outbreak_threshold,
        notifiable=notifiable,
    )


def disease_store(store: Store) -> Store:
    """Species, patient, vet, and condition ready for a diagnosis."""
    make_species(store)
    make_patient(store, admitted_at=SEED_MOMENT)
    make_person(store)
    make_condition(store)
    return store


def make_diagnosis(
    store: Store,
    *,
    patient_code: str = "kite-001",
    condition_slug: str = "avian-influenza",
    diagnosed_on: date = SEED_DATE,
    status: str = "suspected",
    examination_id: int | None = None,
    actor: str = "ada",
) -> Diagnosis:
    return record_diagnosis(
        store,
        actor=actor,
        patient_code=patient_code,
        condition_slug=condition_slug,
        diagnosed_on=diagnosed_on,
        diagnosed_by_slug="vera-vet",
        status=status,
        examination_id=examination_id,
    )


def make_isolation(
    store: Store,
    *,
    diagnosis_id: int,
    starts_on: date = SEED_DATE,
    actor: str = "ada",
) -> Isolation:
    return start_isolation(store, actor=actor, diagnosis_id=diagnosis_id, starts_on=starts_on)
