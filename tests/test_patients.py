from datetime import datetime, timezone

import pytest

from rookery.enclosures import change_enclosure_status, create_enclosure
from rookery.errors import (
    ConflictError,
    InvalidInputError,
    NotFoundError,
    StateTransitionError,
)
from rookery.patients import (
    admit_patient,
    count_patients,
    get_patient,
    list_patients,
    transition_patient,
)
from rookery.species import archive_species, create_species
from rookery.store import Store


@pytest.fixture()
def store() -> Store:
    opened = Store.in_memory()
    create_species(
        opened,
        actor="ada",
        name="Red kite",
        diet_class="carnivore",
        habitat="aviary",
        size_class="large",
    )
    create_enclosure(opened, actor="ada", name="North Aviary", habitat="aviary", capacity_units=8)
    return opened


def admit_kite(store: Store, code: str = "kite-001", **overrides: object) -> None:
    kwargs: dict[str, object] = {
        "actor": "ada",
        "code": code,
        "species_slug": "red-kite",
        "name": "Kite patient",
        "sex": "female",
        "age_class": "adult",
        "weight_g": 1100,
        "found_location": "River bank",
        "condition_notes": "Wing injury",
    }
    kwargs.update(overrides)
    admit_patient(store, **kwargs)  # type: ignore[arg-type]


def test_admit_and_get_patient(store: Store) -> None:
    admit_kite(store, enclosure_slug="north-aviary")
    patient = get_patient(store, "kite-001")
    assert patient.species_slug == "red-kite"
    assert patient.enclosure_slug == "north-aviary"
    assert patient.status == "admitted"
    assert patient.sex == "female"
    assert patient.weight_g == 1100
    assert patient.is_terminal is False
    assert patient.allowed_transitions() == ("deceased", "stabilising", "transferred")
    assert patient.to_dict()["code"] == "kite-001"


def test_admit_defaults_and_no_enclosure(store: Store) -> None:
    admit_patient(store, actor="ada", code="kite-002", species_slug="red-kite", name="Unnamed kite")
    patient = get_patient(store, "kite-002")
    assert patient.sex == "unknown"
    assert patient.age_class == "unknown"
    assert patient.admission_cause == "unknown"
    assert patient.weight_g is None
    assert patient.enclosure_slug is None


def test_admit_refuses_duplicate_code(store: Store) -> None:
    admit_kite(store)
    with pytest.raises(ConflictError) as caught:
        admit_kite(store)
    assert caught.value.code == "conflict"
    assert count_patients(store) == 1


def test_admit_refuses_unknown_and_archived_species(store: Store) -> None:
    with pytest.raises(NotFoundError):
        admit_kite(store, species_slug="dodo")
    archive_species(store, actor="ada", slug="red-kite")
    with pytest.raises(ConflictError):
        admit_kite(store)
    assert count_patients(store) == 0


def test_admit_refuses_unavailable_or_unfit_enclosure(store: Store) -> None:
    create_enclosure(store, actor="ada", name="Small Aviary", habitat="aviary", capacity_units=4)
    with pytest.raises(ConflictError):
        admit_kite(store, enclosure_slug="small-aviary")
    change_enclosure_status(store, actor="ada", slug="north-aviary", new_status="maintenance")
    with pytest.raises(ConflictError):
        admit_kite(store, enclosure_slug="north-aviary")
    with pytest.raises(NotFoundError):
        admit_kite(store, enclosure_slug="ghost")
    assert count_patients(store) == 0


def test_admit_validates_fields(store: Store) -> None:
    with pytest.raises(InvalidInputError):
        admit_kite(store, code="Kite 001")
    with pytest.raises(InvalidInputError):
        admit_kite(store, sex="both")
    with pytest.raises(InvalidInputError):
        admit_kite(store, age_class="ancient")
    with pytest.raises(InvalidInputError):
        admit_kite(store, weight_g=0)
    with pytest.raises(InvalidInputError):
        admit_kite(store, actor="  ")


def test_missing_patient_not_found(store: Store) -> None:
    with pytest.raises(NotFoundError) as caught:
        get_patient(store, "ghost")
    assert caught.value.exit_status == 1


def test_list_and_count_filters(store: Store) -> None:
    admit_kite(store, enclosure_slug="north-aviary")
    admit_kite(store, code="kite-002")
    transition_patient(store, actor="bo", code="kite-002", new_status="stabilising")
    assert count_patients(store) == 2
    assert count_patients(store, status="admitted") == 1
    assert [p.code for p in list_patients(store, status="stabilising")] == ["kite-002"]
    assert [p.code for p in list_patients(store, species_slug="red-kite")] == [
        "kite-001",
        "kite-002",
    ]
    assert [p.code for p in list_patients(store, enclosure_slug="north-aviary")] == ["kite-001"]
    with pytest.raises(InvalidInputError):
        list_patients(store, status="open")
    with pytest.raises(InvalidInputError):
        count_patients(store, status="open")


def test_full_journey_to_release(store: Store) -> None:
    admit_kite(store)
    for status in ("stabilising", "in-care", "ready-for-release"):
        patient = transition_patient(store, actor="bo", code="kite-001", new_status=status)
        assert patient.status == status
    # Release itself is gated on a signed-off assessment; see release gate tests.
    with pytest.raises(StateTransitionError, match="no current passed, signed-off"):
        transition_patient(store, actor="bo", code="kite-001", new_status="released")
    assert get_patient(store, "kite-001").status == "ready-for-release"


def test_release_requires_ready_and_no_skipping_stabilising(store: Store) -> None:
    admit_kite(store)
    with pytest.raises(StateTransitionError):
        transition_patient(store, actor="bo", code="kite-001", new_status="in-care")
    with pytest.raises(StateTransitionError):
        transition_patient(store, actor="bo", code="kite-001", new_status="released")
    transition_patient(store, actor="bo", code="kite-001", new_status="stabilising")
    transition_patient(store, actor="bo", code="kite-001", new_status="in-care")
    with pytest.raises(StateTransitionError) as caught:
        transition_patient(store, actor="bo", code="kite-001", new_status="released")
    assert caught.value.code == "invalid_transition"
    assert get_patient(store, "kite-001").status == "in-care"


def test_relapse_and_setback_transitions(store: Store) -> None:
    admit_kite(store)
    transition_patient(store, actor="bo", code="kite-001", new_status="stabilising")
    transition_patient(store, actor="bo", code="kite-001", new_status="in-care")
    assert (
        transition_patient(store, actor="bo", code="kite-001", new_status="stabilising").status
        == "stabilising"
    )
    transition_patient(store, actor="bo", code="kite-001", new_status="in-care")
    transition_patient(store, actor="bo", code="kite-001", new_status="ready-for-release")
    assert (
        transition_patient(store, actor="bo", code="kite-001", new_status="in-care").status
        == "in-care"
    )


@pytest.mark.parametrize("terminal", ["deceased", "transferred"])
def test_terminal_states_close_record(store: Store, terminal: str) -> None:
    admit_kite(store)
    patient = transition_patient(store, actor="bo", code="kite-001", new_status=terminal)
    assert patient.is_terminal is True
    assert patient.closed_at is not None
    with pytest.raises(StateTransitionError):
        transition_patient(store, actor="bo", code="kite-001", new_status="stabilising")


def test_same_status_and_unknown_status_refused(store: Store) -> None:
    admit_kite(store)
    with pytest.raises(StateTransitionError):
        transition_patient(store, actor="bo", code="kite-001", new_status="admitted")
    with pytest.raises(InvalidInputError):
        transition_patient(store, actor="bo", code="kite-001", new_status="open")
    with pytest.raises(NotFoundError):
        transition_patient(store, actor="bo", code="ghost", new_status="stabilising")


def test_admitted_at_and_audit_trail(store: Store) -> None:
    moment = datetime(2026, 12, 28, 8, 0, tzinfo=timezone.utc)
    admit_kite(store, admitted_at=moment, now=moment)
    assert get_patient(store, "kite-001").admitted_at == "2026-12-28T08:00:00Z"
    transition_patient(store, actor="bo", code="kite-001", new_status="stabilising", now=moment)
    rows = store.connection.execute(
        "SELECT action, actor FROM audit_log WHERE entity = 'patient' ORDER BY id"
    ).fetchall()
    assert [(row["action"], row["actor"]) for row in rows] == [
        ("admit", "ada"),
        ("status:stabilising", "bo"),
    ]


def test_admission_cause_recorded_and_validated(store: Store) -> None:
    admit_kite(store, admission_cause="entangled")
    assert get_patient(store, "kite-001").admission_cause == "entangled"
    with pytest.raises(InvalidInputError, match="admission_cause"):
        admit_kite(store, code="kite-002", admission_cause="bored")
