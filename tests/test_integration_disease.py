"""Cross-module flow: admission to diagnosis to cleared isolation."""

from __future__ import annotations

from datetime import date, datetime, timezone

from helpers_disease import disease_store, make_diagnosis, make_isolation
from rookery.clearance import record_clearance_test
from rookery.diagnoses import get_diagnosis
from rookery.isolations import complete_isolation
from rookery.patients import get_patient
from rookery.store import Store


def test_admission_to_clearance_flow(store: Store) -> None:
    disease_store(store)
    assert get_patient(store, "kite-001").status == "admitted"
    diagnosis = make_diagnosis(store, status="confirmed")
    isolation = make_isolation(store, diagnosis_id=diagnosis.id)
    assert get_patient(store, "kite-001").quarantined is True
    later = datetime(2027, 1, 20, tzinfo=timezone.utc)
    for day in (10, 11):
        record_clearance_test(
            store,
            actor="ada",
            diagnosis_id=diagnosis.id,
            tested_on=date(2027, 1, day),
            result="negative",
            recorded_by_slug="vera-vet",
            now=later,
        )
    complete_isolation(
        store,
        actor="ada",
        isolation_id=isolation.id,
        completed_on=date(2027, 1, 11),
        now=later,
    )
    assert get_diagnosis(store, diagnosis.id).status == "cleared"
    assert get_patient(store, "kite-001").quarantined is False
