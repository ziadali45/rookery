import pytest

from helpers import seed_ready_patient
from rookery.errors import InvalidInputError
from rookery.release_assessments import (
    CriterionInput,
    ReleaseCriterion,
    derive_overall,
    validate_manual_criteria,
)
from rookery.store import Store

PASSING = (
    CriterionInput("mobility", "pass", "strong flight"),
    CriterionInput("feeding", "pass"),
    CriterionInput("predator-awareness", "na"),
)


def test_seed_ready_patient_reaches_ready_for_release(store: Store) -> None:
    patient = seed_ready_patient(store)
    assert patient.status == "ready-for-release"
    assert patient.weight_g == 1300


def test_validate_manual_criteria_orders_and_trims() -> None:
    shuffled = (PASSING[2], PASSING[0], PASSING[1])
    ordered = validate_manual_criteria(shuffled)
    assert [item.criterion for item in ordered] == ["mobility", "feeding", "predator-awareness"]


def test_validate_manual_criteria_refusals() -> None:
    with pytest.raises(InvalidInputError, match="derived"):
        validate_manual_criteria((*PASSING, CriterionInput("weight", "pass")))
    with pytest.raises(InvalidInputError, match="missing criteria: feeding"):
        validate_manual_criteria((PASSING[0], PASSING[2]))
    with pytest.raises(InvalidInputError, match="given twice"):
        validate_manual_criteria((*PASSING, PASSING[0]))
    with pytest.raises(InvalidInputError, match="without evidence"):
        validate_manual_criteria((CriterionInput("mobility", "fail"), PASSING[1], PASSING[2]))


def test_derive_overall() -> None:
    passing = tuple(ReleaseCriterion(item.criterion, item.result, "") for item in PASSING)
    assert derive_overall(passing) == "passed"
    failed = (*passing, ReleaseCriterion("weight", "fail", "under minimum"))
    assert derive_overall(failed) == "failed"
