"""Outbreak check counts confirmed cases inside the window only."""

from __future__ import annotations

from datetime import date

from helpers_disease import disease_store, make_diagnosis
from helpers_seed import make_patient
from rookery.outbreaks import check_outbreak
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
