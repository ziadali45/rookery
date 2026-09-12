from datetime import datetime, timedelta, timezone

import pytest

from helpers import make_patient, make_person, make_species
from rookery.errors import (
    InvalidInputError,
    NotFoundError,
    PermissionRuleError,
    StateTransitionError,
)
from rookery.examinations import latest_examination, list_examinations, record_examination
from rookery.patients import transition_patient
from rookery.people import change_person_status
from rookery.store import Store

ADMITTED = datetime(2026, 12, 20, 9, 0, tzinfo=timezone.utc)
EXAMINED = datetime(2026, 12, 21, 10, 30, tzinfo=timezone.utc)


@pytest.fixture()
def store() -> Store:
    opened = Store.in_memory()
    make_species(opened)
    make_patient(opened, admitted_at=ADMITTED)
    make_person(opened)
    return opened


def examine(store: Store, **overrides: object) -> object:
    kwargs: dict[str, object] = {
        "actor": "ada",
        "patient_code": "kite-001",
        "examiner_slug": "vera-vet",
        "examined_at": EXAMINED,
        "findings": "Wing droop, alert, eating",
        "diagnosis": "Soft tissue injury",
        "prognosis": "fair",
        "body_condition": 4,
        "hydration_percent": 92,
        "temperature_milli_c": 40500,
        "now": EXAMINED + timedelta(days=7),
    }
    kwargs.update(overrides)
    return record_examination(store, **kwargs)  # type: ignore[arg-type]


def test_record_and_list_examination(store: Store) -> None:
    examination = examine(store)
    assert examination.patient_code == "kite-001"  # type: ignore[attr-defined]
    assert examination.examiner_slug == "vera-vet"  # type: ignore[attr-defined]
    assert examination.temperature_milli_c == 40500  # type: ignore[attr-defined]
    assert examination.to_dict()["prognosis"] == "fair"  # type: ignore[attr-defined]
    assert [item.id for item in list_examinations(store, "kite-001")] == [examination.id]  # type: ignore[attr-defined]
    assert latest_examination(store, "kite-001") == examination


def test_latest_is_by_examined_at_not_insertion_order(store: Store) -> None:
    later = examine(store, examined_at=EXAMINED + timedelta(days=2), prognosis="good")
    examine(store)
    assert latest_examination(store, "kite-001") == later
    assert [item.prognosis for item in list_examinations(store, "kite-001")] == [
        "fair",
        "good",
    ]


def test_examiner_must_be_active_vet_or_nurse(store: Store) -> None:
    make_person(store, name="Ken Keeper", email="ken@example.org", role="keeper")
    with pytest.raises(PermissionRuleError):
        examine(store, examiner_slug="ken-keeper")
    change_person_status(store, actor="ada", slug="vera-vet", new_status="on-leave")
    with pytest.raises(PermissionRuleError):
        examine(store)
    assert list_examinations(store, "kite-001") == []


def test_examination_timing_and_terminal_rules(store: Store) -> None:
    with pytest.raises(InvalidInputError):
        examine(store, examined_at=ADMITTED - timedelta(minutes=1))
    with pytest.raises(InvalidInputError):
        examine(store, examined_at=EXAMINED + timedelta(days=30))
    transition_patient(store, actor="ada", code="kite-001", new_status="stabilising")
    transition_patient(store, actor="ada", code="kite-001", new_status="deceased")
    with pytest.raises(StateTransitionError):
        examine(store)


def test_examination_value_validation(store: Store) -> None:
    for overrides in (
        {"prognosis": "hopeless"},
        {"body_condition": 0},
        {"body_condition": 10},
        {"hydration_percent": 101},
        {"temperature_milli_c": 10000},
        {"findings": "  "},
    ):
        with pytest.raises(InvalidInputError):
            examine(store, **overrides)


def test_missing_patient_or_examiner(store: Store) -> None:
    with pytest.raises(NotFoundError):
        examine(store, patient_code="ghost-001")
    with pytest.raises(NotFoundError):
        examine(store, examiner_slug="ghost")
    with pytest.raises(NotFoundError):
        list_examinations(store, "ghost-001")
