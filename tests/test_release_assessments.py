import pytest

from helpers import seed_ready_patient
from rookery.errors import InvalidInputError, NotFoundError
from rookery.release_assessments import (
    CriterionInput,
    ReleaseCriterion,
    derive_overall,
    derived_criteria,
    get_release_assessment,
    list_release_assessments,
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


def test_derived_criteria_from_records() -> None:
    derived = derived_criteria(
        weight_status="not-met",
        current_weight_g=900,
        release_min_weight_g=1200,
        species_habitat="aviary",
        site_habitat="pond",
        quarantined=True,
    )
    assert [(item.criterion, item.result) for item in derived] == [
        ("weight", "fail"),
        ("habitat", "fail"),
        ("quarantine", "fail"),
    ]
    unknown = derived_criteria(
        weight_status="unknown",
        current_weight_g=None,
        release_min_weight_g=None,
        species_habitat="aviary",
        site_habitat=None,
        quarantined=False,
    )
    assert [item.result for item in unknown] == ["na", "na", "pass"]


def test_assessment_reads_before_any_exist(store: Store) -> None:
    seed_ready_patient(store)
    assert list_release_assessments(store, "kite-001") == []
    with pytest.raises(NotFoundError, match="no such release assessment"):
        get_release_assessment(store, 99)
    with pytest.raises(NotFoundError, match="no such patient"):
        list_release_assessments(store, "ghost-001")
