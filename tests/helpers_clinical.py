"""Clinical seed helpers: one admitted kite and one active vet."""

from __future__ import annotations

from datetime import datetime, timezone

from helpers_seed import make_patient, make_person, make_species
from rookery.store import Store

ADMITTED = datetime(2026, 12, 20, 9, 0, tzinfo=timezone.utc)


def clinical_store(admitted_at: datetime = ADMITTED) -> Store:
    """In-memory store with red kite, patient kite-001, vet vera-vet."""
    store = Store.in_memory()
    make_species(store)
    make_patient(store, admitted_at=admitted_at)
    make_person(store)
    return store
