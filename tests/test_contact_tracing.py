"""Contact tracing finds cohabitants inside the exposure window."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from helpers_disease import make_condition, make_diagnosis
from helpers_seed import make_enclosure, make_patient, make_person, make_species
from rookery.contact_tracing import trace_contacts
from rookery.errors import InvalidInputError
from rookery.store import Store

ADMITTED = datetime(2026, 12, 20, 9, 0, tzinfo=timezone.utc)


def test_trace_contacts_overlapping_stay(store: Store) -> None:
    make_species(store)
    make_enclosure(store, capacity_units=16)
    make_patient(store, enclosure_slug="north-aviary", admitted_at=ADMITTED)
    make_patient(
        store,
        code="kite-002",
        name="Second kite",
        enclosure_slug="north-aviary",
        admitted_at=ADMITTED,
    )
    make_person(store)
    make_condition(store)
    diagnosis = make_diagnosis(store)
    contacts = trace_contacts(store, diagnosis.id, window_days=14)
    assert [c.patient_code for c in contacts] == ["kite-002"]
    assert contacts[0].enclosure_slug == "north-aviary"
    assert contacts[0].overlap_starts_on == "2026-12-20"
    assert contacts[0].overlap_days >= 8


def test_trace_unknown_diagnosis_refused(store: Store) -> None:
    with pytest.raises(InvalidInputError):
        trace_contacts(store, 999)
