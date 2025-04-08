"""Care-plan and release seed scenarios built on the seed helpers."""

from __future__ import annotations

from datetime import date, datetime, timezone

from helpers_seed import make_patient, make_person, make_species
from rookery.care_plan_queries import CarePlan
from rookery.care_plans import create_care_plan, transition_care_plan
from rookery.medications import MedicationInstruction
from rookery.patients import Patient, transition_patient
from rookery.release_assessments import ReleaseAssessment, assess_release, sign_off_assessment
from rookery.release_criteria import CriterionInput
from rookery.store import Store

ADMITTED = datetime(2026, 12, 20, 9, 0, tzinfo=timezone.utc)


def seed_active_care_plan(store: Store, *, weight_g: int | None = 1000) -> CarePlan:
    """Species, patient, vet, and an active plan with one daily medication."""
    make_species(store)
    make_patient(store, weight_g=weight_g, admitted_at=ADMITTED)
    make_person(store)
    plan = create_care_plan(
        store,
        actor="ada",
        patient_code="kite-001",
        created_by_slug="vera-vet",
        starts_on=date(2026, 12, 21),
        ends_on=date(2026, 12, 28),
        feeding_instructions="Two mice daily",
        medications=(
            MedicationInstruction(
                name="Meloxicam", dose_milli_mg_per_kg=500, frequency_hours=24, route="oral"
            ),
        ),
    )
    return transition_care_plan(store, actor="ada", plan_id=plan.id, new_status="active")


def seed_ready_patient(
    store: Store,
    *,
    weight_g: int | None = 1300,
    release_min_weight_g: int | None = 1200,
    protected: bool = False,
) -> Patient:
    """Species, two vets, and a patient walked to ready-for-release."""
    make_species(store, release_min_weight_g=release_min_weight_g, protected=protected)
    make_person(store)
    make_person(store, name="Victor Vet", email="victor@example.org")
    patient = make_patient(store, weight_g=weight_g, admitted_at=ADMITTED)
    for status in ("stabilising", "in-care", "ready-for-release"):
        patient = transition_patient(store, actor="ada", code=patient.code, new_status=status)
    return patient


PASSING_CRITERIA = (
    CriterionInput("mobility", "pass", "strong flight"),
    CriterionInput("feeding", "pass"),
    CriterionInput("predator-awareness", "na"),
)


def assess_kite(
    store: Store,
    *,
    assessor_slug: str = "vera-vet",
    assessed_on: date = date(2026, 12, 27),
    criteria: tuple[CriterionInput, ...] = PASSING_CRITERIA,
    site_slug: str | None = None,
) -> ReleaseAssessment:
    return assess_release(
        store,
        actor="ada",
        patient_code="kite-001",
        assessor_slug=assessor_slug,
        assessed_on=assessed_on,
        criteria=criteria,
        site_slug=site_slug,
    )


def seed_released_patient(store: Store) -> Patient:
    """Ready patient assessed, signed off, and released on 2026-12-28."""
    seed_ready_patient(store)
    assessment = assess_kite(store)
    moment = datetime(2026, 12, 28, 9, 0, tzinfo=timezone.utc)
    sign_off_assessment(
        store, actor="ada", assessment_id=assessment.id, signer_slug="victor-vet", now=moment
    )
    return transition_patient(
        store, actor="ada", code="kite-001", new_status="released", now=moment
    )
