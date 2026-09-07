"""Outbreak check counts confirmed cases inside the window only."""

from __future__ import annotations

from datetime import date

import pytest

from helpers_disease import disease_store, make_diagnosis
from helpers_seed import make_patient
from rookery.diagnoses import list_diagnoses, transition_diagnosis
from rookery.errors import ConflictError
from rookery.outbreaks import (
    check_outbreak,
    close_outbreak,
    declare_outbreak,
    list_outbreaks,
)
from rookery.store import Store


def test_threshold_not_met_with_one_case(store: Store) -> None:
    disease_store(store)
    make_diagnosis(store, status="confirmed")
    check = check_outbreak(store, "avian-influenza", as_of=date(2026, 12, 28))
    assert check.confirmed_cases == 1
    assert check.threshold == 3
    assert check.threshold_met is False


def test_suspected_cases_do_not_count(store: Store) -> None:
    disease_store(store)
    make_diagnosis(store)
    make_patient(store, code="kite-002", name="Second kite")
    make_diagnosis(store, patient_code="kite-002")
    check = check_outbreak(store, "avian-influenza", as_of=date(2026, 12, 28))
    assert check.confirmed_cases == 0


def test_declare_below_threshold_refused(store: Store) -> None:
    disease_store(store)
    make_diagnosis(store, status="confirmed")
    with pytest.raises(ConflictError, match="threshold"):
        declare_outbreak(
            store,
            actor="ada",
            condition_slug="avian-influenza",
            declared_on=date(2026, 12, 28),
            declared_by_slug="vera-vet",
        )


def test_declare_at_threshold(store: Store) -> None:
    disease_store(store)
    make_diagnosis(store, status="confirmed")
    for code in ("kite-002", "kite-003"):
        make_patient(store, code=code, name=f"Kite {code}")
        make_diagnosis(store, patient_code=code, status="confirmed")
    outbreak = declare_outbreak(
        store,
        actor="ada",
        condition_slug="avian-influenza",
        declared_on=date(2026, 12, 28),
        declared_by_slug="vera-vet",
    )
    assert outbreak.case_count == 3
    assert [row.id for row in list_outbreaks(store, status="active")] == [outbreak.id]
    with pytest.raises(ConflictError, match="already active"):
        declare_outbreak(
            store,
            actor="ada",
            condition_slug="avian-influenza",
            declared_on=date(2026, 12, 28),
            declared_by_slug="vera-vet",
        )
    with pytest.raises(ConflictError, match="still open"):
        close_outbreak(store, actor="ada", outbreak_id=outbreak.id, closed_on=date(2026, 12, 28))
    for code in ("kite-001", "kite-002", "kite-003"):
        for diagnosis in list_diagnoses(store, code, status="confirmed"):
            transition_diagnosis(
                store, actor="ada", diagnosis_id=diagnosis.id, new_status="ruled-out"
            )
    closed = close_outbreak(
        store,
        actor="ada",
        outbreak_id=outbreak.id,
        closed_on=date(2026, 12, 28),
        closure_note="all ruled out",
    )
    assert closed.status == "closed"
