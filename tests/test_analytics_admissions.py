from datetime import date, datetime, timezone

from helpers import make_patient, make_species
from rookery.analytics_admissions import (
    admissions_by_cause,
    admissions_by_month,
    admissions_by_species,
)
from rookery.store import Store


def seed_patients(store: Store) -> None:
    make_species(store)
    make_species(
        store,
        name="Barn owl",
        diet_class="carnivore",
        habitat="aviary",
        size_class="medium",
    )
    make_patient(
        store,
        code="kite-001",
        admission_cause="injured",
        admitted_at=datetime(2026, 11, 3, tzinfo=timezone.utc),
    )
    make_patient(
        store,
        code="kite-002",
        admission_cause="injured",
        admitted_at=datetime(2026, 12, 3, tzinfo=timezone.utc),
    )
    make_patient(
        store,
        code="owl-001",
        species_slug="barn-owl",
        admission_cause="orphaned",
        admitted_at=datetime(2026, 12, 4, tzinfo=timezone.utc),
    )


def test_admissions_grouped_with_shares(store: Store) -> None:
    seed_patients(store)
    by_species = admissions_by_species(store)
    assert [(row.group_key, row.patient_count, row.share_bp) for row in by_species] == [
        ("red-kite", 2, 6667),
        ("barn-owl", 1, 3333),
    ]
    assert [(row.group_key, row.patient_count) for row in admissions_by_month(store)] == [
        ("2026-12", 2),
        ("2026-11", 1),
    ]
    assert [(row.group_key, row.patient_count) for row in admissions_by_cause(store)] == [
        ("injured", 2),
        ("orphaned", 1),
    ]


def test_admissions_period_filter(store: Store) -> None:
    seed_patients(store)
    rows = admissions_by_species(store, start=date(2026, 12, 1), end=date(2026, 12, 31))
    assert [(row.group_key, row.share_bp) for row in rows] == [
        ("barn-owl", 5000),
        ("red-kite", 5000),
    ]
    assert admissions_by_species(store, start=date(2027, 1, 1)) == []
