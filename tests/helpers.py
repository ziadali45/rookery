"""Shared test helpers: one home for CLI invocation and seed data.

CLI tests used to repeat the same argument lists in every file, which
inflated duplication and made flag changes a multi-file edit. Tests now
call these helpers and state only what differs from the defaults.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from typing import Any

import pytest

from rookery.care_plan_queries import CarePlan
from rookery.care_plans import create_care_plan, transition_care_plan
from rookery.cli import main
from rookery.enclosures import Enclosure, create_enclosure
from rookery.medications import MedicationInstruction
from rookery.patients import Patient, admit_patient, transition_patient
from rookery.people import Person, Qualification, add_person, grant_qualification
from rookery.release_assessments import ReleaseAssessment, assess_release, sign_off_assessment
from rookery.release_criteria import CriterionInput
from rookery.species import Species, create_species
from rookery.stock_batches import StockBatch, receive_batch
from rookery.stock_items import StockItem, create_stock_item
from rookery.store import Store


def run_cli(db: str, *args: str) -> int:
    return main(["--db", db, *args])


def run_cli_json(db: str, *args: str) -> int:
    return main(["--db", db, "--json", *args])


def json_out(capsys: pytest.CaptureFixture[str]) -> Any:
    """Parse the JSON document a CLI command just printed."""
    return json.loads(capsys.readouterr().out)


def json_rows(capsys: pytest.CaptureFixture[str]) -> Any:
    """Parse the ``rows`` list a JSON list command just printed."""
    return json_out(capsys)["rows"]


def add_species_cli(
    db: str,
    *,
    name: str = "Red kite",
    diet_class: str = "carnivore",
    habitat: str = "aviary",
    size_class: str = "large",
    actor: str = "ada",
    extra: tuple[str, ...] = (),
) -> int:
    return run_cli(
        db,
        "species",
        "add",
        "--actor",
        actor,
        "--name",
        name,
        "--diet-class",
        diet_class,
        "--habitat",
        habitat,
        "--size-class",
        size_class,
        *extra,
    )


def add_enclosure_cli(
    db: str,
    *,
    name: str = "North Aviary",
    habitat: str = "aviary",
    capacity_units: int = 8,
    actor: str = "ada",
    extra: tuple[str, ...] = (),
) -> int:
    return run_cli(
        db,
        "enclosure",
        "add",
        "--actor",
        actor,
        "--name",
        name,
        "--habitat",
        habitat,
        "--capacity-units",
        str(capacity_units),
        *extra,
    )


def admit_patient_cli(
    db: str,
    *,
    code: str = "kite-001",
    species: str = "red-kite",
    name: str = "Kite patient",
    actor: str = "ada",
    extra: tuple[str, ...] = (),
) -> int:
    return run_cli(
        db,
        "patient",
        "admit",
        "--actor",
        actor,
        "--code",
        code,
        "--species",
        species,
        "--name",
        name,
        *extra,
    )


def add_person_cli(
    db: str,
    *,
    name: str = "Vera Vet",
    email: str = "vera@example.org",
    role: str = "vet",
    joined_on: str = "2026-01-05",
    actor: str = "ada",
    extra: tuple[str, ...] = (),
) -> int:
    return run_cli(
        db,
        "people",
        "add",
        "--actor",
        actor,
        "--name",
        name,
        "--email",
        email,
        "--role",
        role,
        "--joined-on",
        joined_on,
        *extra,
    )


def add_exam_cli(db: str, *extra: str) -> int:
    return run_cli(
        db,
        "exam",
        "add",
        "--actor",
        "ada",
        "--patient",
        "kite-001",
        "--examiner",
        "vera-vet",
        "--examined-at",
        "2026-12-21T10:30:00Z",
        "--findings",
        "Wing droop, alert",
        "--prognosis",
        "fair",
        "--body-condition",
        "4",
        *extra,
    )


def create_care_plan_cli(db: str, *extra: str) -> int:
    return run_cli(
        db,
        "care-plan",
        "create",
        "--actor",
        "ada",
        "--patient",
        "kite-001",
        "--created-by",
        "vera-vet",
        "--starts-on",
        "2026-12-21",
        "--ends-on",
        "2026-12-28",
        "--feeding",
        "Two mice daily",
        "--medication",
        "Meloxicam:500:24:oral",
        *extra,
    )


def make_species(
    store: Store,
    *,
    name: str = "Red kite",
    diet_class: str = "carnivore",
    habitat: str = "aviary",
    size_class: str = "large",
    actor: str = "ada",
    solitary: bool = False,
    release_min_weight_g: int | None = None,
) -> Species:
    return create_species(
        store,
        actor=actor,
        name=name,
        diet_class=diet_class,
        habitat=habitat,
        size_class=size_class,
        solitary=solitary,
        release_min_weight_g=release_min_weight_g,
    )


def make_enclosure(
    store: Store,
    *,
    name: str = "North Aviary",
    habitat: str = "aviary",
    capacity_units: int = 8,
    actor: str = "ada",
) -> Enclosure:
    return create_enclosure(
        store, actor=actor, name=name, habitat=habitat, capacity_units=capacity_units
    )


def make_patient(
    store: Store,
    *,
    code: str = "kite-001",
    species_slug: str = "red-kite",
    name: str = "Kite patient",
    actor: str = "ada",
    enclosure_slug: str | None = None,
    quarantined: bool = False,
    weight_g: int | None = None,
    admitted_at: datetime | None = None,
) -> Patient:
    return admit_patient(
        store,
        actor=actor,
        code=code,
        species_slug=species_slug,
        name=name,
        enclosure_slug=enclosure_slug,
        quarantined=quarantined,
        weight_g=weight_g,
        admitted_at=admitted_at,
    )


def seed_kite_and_aviary(store: Store) -> None:
    make_species(store)
    make_enclosure(store)


def make_person(
    store: Store,
    *,
    name: str = "Vera Vet",
    email: str = "vera@example.org",
    role: str = "vet",
    joined_on: date = date(2026, 1, 5),
    actor: str = "ada",
) -> Person:
    return add_person(store, actor=actor, name=name, email=email, role=role, joined_on=joined_on)


def qualify_person(
    store: Store,
    *,
    person_slug: str = "vera-vet",
    kind: str = "medication",
    issued_on: date = date(2026, 2, 1),
    expires_on: date = date(2027, 2, 1),
    actor: str = "ada",
) -> Qualification:
    return grant_qualification(
        store,
        actor=actor,
        person_slug=person_slug,
        kind=kind,
        issued_on=issued_on,
        expires_on=expires_on,
    )


def add_shift_cli(db: str, *extra: str) -> int:
    return run_cli(
        db,
        "shift",
        "add",
        "--actor",
        "ada",
        "--person",
        "vera-vet",
        "--role",
        "vet",
        "--starts-at",
        "2026-12-22T08:00:00+00:00",
        "--ends-at",
        "2026-12-22T16:00:00+00:00",
        *extra,
    )


def make_stock_item(
    store: Store,
    *,
    name: str = "Meloxicam",
    kind: str = "medicine",
    unit: str = "millilitre",
    reorder_threshold_milli: int = 0,
    actor: str = "ada",
) -> StockItem:
    return create_stock_item(
        store,
        actor=actor,
        name=name,
        kind=kind,
        unit=unit,
        reorder_threshold_milli=reorder_threshold_milli,
    )


def receive_stock(
    store: Store,
    *,
    item_slug: str = "meloxicam",
    lot_code: str = "lot-a",
    quantity_milli: int = 10_000,
    received_on: date = date(2026, 12, 1),
    expiry_on: date = date(2027, 6, 1),
    unit_cost_cents: int = 250,
    actor: str = "ada",
) -> StockBatch:
    return receive_batch(
        store,
        actor=actor,
        item_slug=item_slug,
        lot_code=lot_code,
        quantity_milli=quantity_milli,
        received_on=received_on,
        expiry_on=expiry_on,
        unit_cost_cents=unit_cost_cents,
    )


def add_stock_item_cli(db: str, *extra: str) -> int:
    return run_cli(
        db,
        "stock",
        "item",
        "add",
        "--actor",
        "ada",
        "--name",
        "Meloxicam",
        "--kind",
        "medicine",
        "--unit",
        "millilitre",
        *extra,
    )


def receive_batch_cli(db: str, *extra: str) -> int:
    return run_cli(
        db,
        "stock",
        "batch",
        "receive",
        "--actor",
        "ada",
        "--item",
        "meloxicam",
        "--lot-code",
        "lot-a",
        "--quantity-milli",
        "10000",
        "--received-on",
        "2026-12-01",
        "--expiry-on",
        "2027-06-01",
        "--unit-cost-cents",
        "250",
        *extra,
    )


def seed_active_care_plan(store: Store, *, weight_g: int | None = 1000) -> CarePlan:
    """Species, patient, vet, and an active plan with one daily medication."""
    make_species(store)
    make_patient(
        store,
        weight_g=weight_g,
        admitted_at=datetime(2026, 12, 20, 9, 0, tzinfo=timezone.utc),
    )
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
    store: Store, *, weight_g: int | None = 1300, release_min_weight_g: int | None = 1200
) -> Patient:
    """Species, two vets, and a patient walked to ready-for-release."""
    make_species(store, release_min_weight_g=release_min_weight_g)
    make_person(store)
    make_person(store, name="Victor Vet", email="victor@example.org")
    patient = make_patient(
        store,
        weight_g=weight_g,
        admitted_at=datetime(2026, 12, 20, 9, 0, tzinfo=timezone.utc),
    )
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
