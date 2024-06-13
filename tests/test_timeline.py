from datetime import timedelta

import pytest

from helpers import ADMITTED, clinical_store
from rookery.errors import InvalidInputError
from rookery.examinations import record_examination
from rookery.store import Store
from rookery.timeline import patient_timeline
from rookery.weights import record_weight


@pytest.fixture()
def store() -> Store:
    opened = clinical_store()
    record_weight(
        opened,
        actor="ada",
        patient_code="kite-001",
        weight_g=900,
        recorded_at=ADMITTED + timedelta(hours=1),
        now=ADMITTED + timedelta(days=2),
    )
    record_examination(
        opened,
        actor="ada",
        patient_code="kite-001",
        examiner_slug="vera-vet",
        examined_at=ADMITTED + timedelta(days=1),
        findings="Alert",
        prognosis="fair",
        body_condition=4,
        now=ADMITTED + timedelta(days=2),
    )
    return opened


def test_timeline_chronological_and_paginated(store: Store) -> None:
    entries = patient_timeline(store, "kite-001")
    assert [(entry.kind, entry.summary) for entry in entries] == [
        ("weight", "900 g"),
        ("examination", "fair"),
    ]
    assert [entry.kind for entry in patient_timeline(store, "kite-001", limit=1, offset=1)] == [
        "examination"
    ]
    assert patient_timeline(store, "kite-001", kind="incident") == []


def test_timeline_refusals(store: Store) -> None:
    with pytest.raises(InvalidInputError):
        patient_timeline(store, "kite-001", kind="sighting")
    with pytest.raises(InvalidInputError):
        patient_timeline(store, "kite-001", limit=0)
