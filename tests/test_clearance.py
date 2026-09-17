"""Clearance tests: a positive resets the consecutive run."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from helpers_disease import disease_store, make_diagnosis
from rookery.clearance import (
    consecutive_negatives,
    list_clearance_tests,
    record_clearance_test,
)
from rookery.errors import InvalidInputError
from rookery.store import Store


def record(store: Store, diagnosis_id: int, day: int, result: str) -> None:
    record_clearance_test(
        store,
        actor="ada",
        diagnosis_id=diagnosis_id,
        tested_on=date(2026, 12, day),
        result=result,
        recorded_by_slug="vera-vet",
        now=datetime(2027, 1, 2, tzinfo=timezone.utc),
    )


def test_consecutive_negatives_reset_on_positive(store: Store) -> None:
    disease_store(store)
    diagnosis = make_diagnosis(store)
    record(store, diagnosis.id, 28, "negative")
    record(store, diagnosis.id, 29, "negative")
    assert consecutive_negatives(store, diagnosis.id) == 2
    record(store, diagnosis.id, 30, "positive")
    assert consecutive_negatives(store, diagnosis.id) == 0
    record(store, diagnosis.id, 31, "negative")
    assert consecutive_negatives(store, diagnosis.id) == 1
    assert len(list_clearance_tests(store, diagnosis.id)) == 4


def test_clearance_before_diagnosis_refused(store: Store) -> None:
    disease_store(store)
    diagnosis = make_diagnosis(store)
    with pytest.raises(InvalidInputError):
        record(store, diagnosis.id, 27, "negative")
