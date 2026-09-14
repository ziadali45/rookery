"""Disease reports aggregate diagnoses and isolations."""

from __future__ import annotations

from datetime import date, datetime, timezone

from helpers_disease import disease_store, make_diagnosis, make_isolation
from rookery.clearance import record_clearance_test
from rookery.disease_reports import (
    cases_by_condition,
    clearance_pending,
    isolation_pressure,
    notifiable_cases,
    outbreak_summary,
)
from rookery.store import Store


def test_cases_and_pressure(store: Store) -> None:
    disease_store(store)
    diagnosis = make_diagnosis(store, status="confirmed")
    make_isolation(store, diagnosis_id=diagnosis.id)
    rows = cases_by_condition(store)
    assert rows[0].condition_slug == "avian-influenza"
    assert rows[0].confirmed == 1
    pressure = isolation_pressure(store, as_of=date(2027, 1, 12))
    assert pressure.active == 1
    assert pressure.overdue == 1
    cases = notifiable_cases(store)
    assert [(c.patient_code, c.status) for c in cases] == [("kite-001", "confirmed")]
    pending = clearance_pending(store, as_of=date(2027, 1, 12))
    assert [(p.patient_code, p.negatives, p.required) for p in pending] == [("kite-001", 0, 2)]
    assert clearance_pending(store, as_of=date(2027, 1, 10)) == []
    later = datetime(2027, 1, 20, tzinfo=timezone.utc)
    for day, result in ((10, "negative"), (11, "positive"), (12, "negative")):
        record_clearance_test(
            store,
            actor="ada",
            diagnosis_id=diagnosis.id,
            tested_on=date(2027, 1, day),
            result=result,
            recorded_by_slug="vera-vet",
            now=later,
        )
    assert clearance_pending(store, as_of=date(2027, 1, 12))[0].negatives == 1
    assert outbreak_summary(store) == []
