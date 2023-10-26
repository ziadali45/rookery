from datetime import date

import pytest

from helpers import make_patient, make_person, make_species, seed_ready_patient
from rookery.errors import (
    InvalidInputError,
    NotFoundError,
    PermissionRuleError,
    StateTransitionError,
)
from rookery.release_assessments import (
    CriterionInput,
    ReleaseCriterion,
    assess_release,
    derive_overall,
    derived_criteria,
    get_release_assessment,
    list_release_assessments,
    validate_manual_criteria,
)
from rookery.release_sites import create_release_site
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


def test_assess_release_passes_with_derived_criteria(store: Store) -> None:
    seed_ready_patient(store)
    create_release_site(store, actor="ada", name="High Aviary", habitat="aviary")
    assessment = assess_release(
        store,
        actor="ada",
        patient_code="kite-001",
        assessor_slug="vera-vet",
        assessed_on=date(2026, 12, 27),
        criteria=PASSING,
        site_slug="high-aviary",
    )
    assert assessment.overall == "passed"
    assert assessment.expires_on == "2027-01-10"
    assert assessment.signed_by_slug is None
    results = {item.criterion: item.result for item in assessment.criteria}
    assert results == {
        "weight": "pass",
        "habitat": "pass",
        "quarantine": "pass",
        "mobility": "pass",
        "feeding": "pass",
        "predator-awareness": "na",
    }
    assert list_release_assessments(store, "kite-001") == [assessment]


def test_assess_release_fails_underweight(store: Store) -> None:
    seed_ready_patient(store, weight_g=900)
    assessment = assess_release(
        store,
        actor="ada",
        patient_code="kite-001",
        assessor_slug="vera-vet",
        assessed_on=date(2026, 12, 27),
        criteria=PASSING,
    )
    assert assessment.overall == "failed"
    weight = next(item for item in assessment.criteria if item.criterion == "weight")
    assert weight.result == "fail"
    assert "900g below minimum 1200g" in weight.evidence


def test_assess_release_refusals(store: Store) -> None:
    make_species(store)
    make_person(store, name="Kev Keeper", email="kev@example.org", role="keeper")
    make_patient(store)
    with pytest.raises(StateTransitionError, match="only ready-for-release"):
        assess_release(
            store,
            actor="ada",
            patient_code="kite-001",
            assessor_slug="kev-keeper",
            assessed_on=date(2026, 12, 27),
            criteria=PASSING,
        )


def test_assess_release_requires_active_vet(store: Store) -> None:
    seed_ready_patient(store)
    make_person(store, name="Kev Keeper", email="kev@example.org", role="keeper")
    with pytest.raises(PermissionRuleError, match="must be an active vet"):
        assess_release(
            store,
            actor="ada",
            patient_code="kite-001",
            assessor_slug="kev-keeper",
            assessed_on=date(2026, 12, 27),
            criteria=PASSING,
        )
    with pytest.raises(InvalidInputError, match="in the future"):
        assess_release(
            store,
            actor="ada",
            patient_code="kite-001",
            assessor_slug="vera-vet",
            assessed_on=date(2999, 1, 1),
            criteria=PASSING,
        )
