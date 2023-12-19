from datetime import date, datetime, timezone

import pytest

from helpers import make_patient, make_person, make_species, qualify_person
from rookery.care_plan_queries import (
    active_care_plan,
    get_care_plan,
    list_care_plans,
    plan_doses,
)
from rookery.care_plans import create_care_plan, transition_care_plan
from rookery.errors import (
    ConflictError,
    InvalidInputError,
    NotFoundError,
    PermissionRuleError,
    StateTransitionError,
)
from rookery.medications import MedicationInstruction, dose_milli_mg
from rookery.patients import transition_patient
from rookery.store import Store

START = date(2026, 12, 21)
END = date(2026, 12, 28)
MEDS = (
    MedicationInstruction(
        name="Meloxicam", dose_milli_mg_per_kg=500, frequency_hours=24, route="oral"
    ),
    MedicationInstruction(
        name="Enrofloxacin", dose_milli_mg_per_kg=10000, frequency_hours=12, route="oral"
    ),
)


@pytest.fixture()
def store() -> Store:
    opened = Store.in_memory()
    make_species(opened)
    make_patient(
        opened,
        weight_g=1000,
        admitted_at=datetime(2026, 12, 20, 9, 0, tzinfo=timezone.utc),
    )
    make_person(opened)
    return opened


def make_plan(store: Store, **overrides: object) -> object:
    kwargs: dict[str, object] = {
        "actor": "ada",
        "patient_code": "kite-001",
        "created_by_slug": "vera-vet",
        "starts_on": START,
        "ends_on": END,
        "feeding_instructions": "Two mice daily",
        "medications": MEDS,
    }
    kwargs.update(overrides)
    return create_care_plan(store, **kwargs)  # type: ignore[arg-type]


def test_create_draft_plan_with_medications(store: Store) -> None:
    plan = make_plan(store)
    assert plan.status == "draft"  # type: ignore[attr-defined]
    assert [item.name for item in plan.medications] == ["Meloxicam", "Enrofloxacin"]  # type: ignore[attr-defined]
    assert get_care_plan(store, plan.id) == plan  # type: ignore[attr-defined]
    assert list_care_plans(store, "kite-001") == [plan]
    assert plan.to_dict()["medications"][0]["dose_milli_mg_per_kg"] == 500  # type: ignore[attr-defined]


def test_activation_supersedes_previous_active_plan(store: Store) -> None:
    first = make_plan(store)
    second = make_plan(store, starts_on=date(2026, 12, 22))
    transition_care_plan(store, actor="ada", plan_id=first.id, new_status="active")  # type: ignore[attr-defined]
    assert active_care_plan(store, "kite-001").id == first.id  # type: ignore[attr-defined,union-attr]
    transition_care_plan(store, actor="ada", plan_id=second.id, new_status="active")  # type: ignore[attr-defined]
    assert get_care_plan(store, first.id).status == "completed"  # type: ignore[attr-defined]
    assert active_care_plan(store, "kite-001").id == second.id  # type: ignore[attr-defined,union-attr]
    assert len(list_care_plans(store, "kite-001", status="active")) == 1


def test_plan_transitions_are_explicit(store: Store) -> None:
    plan = make_plan(store)
    with pytest.raises(StateTransitionError):
        transition_care_plan(store, actor="ada", plan_id=plan.id, new_status="completed")  # type: ignore[attr-defined]
    transition_care_plan(store, actor="ada", plan_id=plan.id, new_status="active")  # type: ignore[attr-defined]
    with pytest.raises(StateTransitionError):
        transition_care_plan(store, actor="ada", plan_id=plan.id, new_status="active")  # type: ignore[attr-defined]
    done = transition_care_plan(store, actor="ada", plan_id=plan.id, new_status="completed")  # type: ignore[attr-defined]
    assert done.status == "completed"
    with pytest.raises(StateTransitionError):
        transition_care_plan(store, actor="ada", plan_id=plan.id, new_status="cancelled")  # type: ignore[attr-defined]


def test_author_must_be_qualified(store: Store) -> None:
    make_person(store, name="Ken Keeper", email="ken@example.org", role="keeper")
    with pytest.raises(PermissionRuleError):
        make_plan(store, created_by_slug="ken-keeper")
    qualify_person(
        store,
        person_slug="ken-keeper",
        issued_on=date(2026, 1, 1),
        expires_on=date(2026, 12, 31),
    )
    assert make_plan(store, created_by_slug="ken-keeper").status == "draft"  # type: ignore[attr-defined]
    with pytest.raises(PermissionRuleError):
        make_plan(
            store,
            created_by_slug="ken-keeper",
            starts_on=date(2027, 2, 1),
            ends_on=date(2027, 2, 7),
        )


def test_plan_validation(store: Store) -> None:
    with pytest.raises(InvalidInputError):
        make_plan(store, ends_on=date(2026, 12, 20))
    duplicate = (
        *MEDS,
        MedicationInstruction(
            name="meloxicam", dose_milli_mg_per_kg=100, frequency_hours=24, route="oral"
        ),
    )
    with pytest.raises(InvalidInputError):
        make_plan(store, medications=duplicate)
    bad_rate = (
        MedicationInstruction(name="X", dose_milli_mg_per_kg=0, frequency_hours=24, route="oral"),
    )
    with pytest.raises(InvalidInputError):
        make_plan(store, medications=bad_rate)
    bad_route = (
        MedicationInstruction(
            name="X", dose_milli_mg_per_kg=100, frequency_hours=24, route="rectal"
        ),
    )
    with pytest.raises(InvalidInputError):
        make_plan(store, medications=bad_route)
    with pytest.raises(NotFoundError):
        make_plan(store, patient_code="ghost-001")
    with pytest.raises(NotFoundError):
        get_care_plan(store, 999)


def test_terminal_patient_refuses_plans(store: Store) -> None:
    plan = make_plan(store)
    transition_patient(store, actor="ada", code="kite-001", new_status="stabilising")
    transition_patient(store, actor="ada", code="kite-001", new_status="deceased")
    with pytest.raises(StateTransitionError):
        make_plan(store)
    with pytest.raises(StateTransitionError):
        transition_care_plan(store, actor="ada", plan_id=plan.id, new_status="active")  # type: ignore[attr-defined]


def test_dose_arithmetic_is_exact_and_half_up() -> None:
    # 0.5 mg/kg for a 1 kg patient is 0.5 mg = 500 milli-mg.
    assert dose_milli_mg(500, 1000) == 500
    # 10 mg/kg for 850 g is 8.5 mg.
    assert dose_milli_mg(10000, 850) == 8500
    # Half-up: 1 milli-mg/kg * 500 g = 0.5 milli-mg rounds to 1.
    assert dose_milli_mg(1, 500) == 1
    assert dose_milli_mg(1, 499) == 0
    with pytest.raises(InvalidInputError):
        dose_milli_mg(0, 1000)
    with pytest.raises(InvalidInputError):
        dose_milli_mg(500, 0)


def test_plan_doses_use_current_weight(store: Store) -> None:
    plan = make_plan(store)
    doses = plan_doses(store, plan.id)  # type: ignore[attr-defined]
    assert [(dose.medication_name, dose.dose_milli_mg) for dose in doses] == [
        ("Meloxicam", 500),
        ("Enrofloxacin", 10000),
    ]
    assert all(dose.weight_g == 1000 for dose in doses)


def test_plan_doses_refuse_unknown_weight(store: Store) -> None:
    make_patient(store, code="kite-002", name="Unweighed kite")
    plan = make_plan(store, patient_code="kite-002")
    with pytest.raises(ConflictError):
        plan_doses(store, plan.id)  # type: ignore[attr-defined]
    empty = make_plan(store, patient_code="kite-002", medications=())
    assert plan_doses(store, empty.id) == []  # type: ignore[attr-defined]
