"""Clinical seed helpers: one admitted kite and one active vet."""

from __future__ import annotations

from datetime import datetime, timezone

from helpers_seed import make_patient, make_person, make_species
from rookery.lab_ranges import set_reference_range
from rookery.lab_types import create_lab_test_type
from rookery.store import Store

ADMITTED = datetime(2026, 12, 20, 9, 0, tzinfo=timezone.utc)


def invoke(
    function: object, store: Store, defaults: dict[str, object], overrides: dict[str, object]
) -> object:
    """Call a domain function with test defaults plus stated overrides."""
    return function(store, **{**defaults, **overrides})  # type: ignore[operator]


def clinical_store(admitted_at: datetime = ADMITTED) -> Store:
    """In-memory store with red kite, patient kite-001, vet vera-vet."""
    store = Store.in_memory()
    make_species(store)
    make_patient(store, admitted_at=admitted_at)
    make_person(store)
    return store


def seed_glucose(store: Store, *, with_range: bool = True) -> None:
    """Glucose test type, optionally with a red-kite reference range."""
    create_lab_test_type(store, actor="ada", name="Glucose", unit="mmol/L")
    if with_range:
        set_reference_range(
            store,
            actor="ada",
            test_type_slug="glucose",
            species_slug="red-kite",
            low_milli=8000,
            high_milli=16000,
        )
