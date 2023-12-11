from datetime import date, datetime, timezone

import pytest

from helpers import make_patient, make_person, make_species, seed_active_care_plan
from rookery.care_task_queries import get_care_task, list_care_tasks, overdue_care_tasks
from rookery.care_tasks import complete_care_task, generate_care_tasks, skip_care_task
from rookery.errors import (
    ConflictError,
    InvalidInputError,
    NotFoundError,
    PermissionRuleError,
    StateTransitionError,
)
from rookery.store import Store

FROM = date(2026, 12, 21)
TO = date(2026, 12, 22)


def generate(store: Store, from_date: date = FROM, to_date: date = TO) -> object:
    return generate_care_tasks(
        store, actor="ada", patient_code="kite-001", from_date=from_date, to_date=to_date
    )


def test_generate_feeding_and_medication_tasks_idempotently(store: Store) -> None:
    seed_active_care_plan(store)
    result = generate(store)
    assert result.created == 4  # type: ignore[attr-defined]
    assert result.already_existed == 0  # type: ignore[attr-defined]
    again = generate(store)
    assert again.created == 0  # type: ignore[attr-defined]
    assert again.already_existed == 4  # type: ignore[attr-defined]
    first = get_care_task(store, 1)
    assert (first.kind, first.due_at, first.status) == (
        "feeding",
        "2026-12-21T08:00:00Z",
        "pending",
    )


def test_generate_refuses_range_outside_plan(store: Store) -> None:
    seed_active_care_plan(store)
    with pytest.raises(InvalidInputError):
        generate(store, date(2026, 12, 20), TO)
    with pytest.raises(InvalidInputError):
        generate(store, TO, FROM)


def test_generate_without_active_plan_conflicts(store: Store) -> None:
    make_species(store)
    make_patient(store)
    with pytest.raises(ConflictError):
        generate(store)


def test_missing_task_not_found(store: Store) -> None:
    with pytest.raises(NotFoundError):
        get_care_task(store, 99)


def test_list_and_overdue_tasks(store: Store) -> None:
    seed_active_care_plan(store)
    generate(store)
    assert [t.id for t in list_care_tasks(store, patient_code="kite-001")] == [1, 3, 2, 4]
    assert [t.id for t in list_care_tasks(store, due_on=TO)] == [2, 4]
    assert list_care_tasks(store, status="done") == []
    moment = datetime(2026, 12, 22, 9, tzinfo=timezone.utc)
    assert [t.id for t in overdue_care_tasks(store, now=moment)] == [1, 3, 2, 4]
    early = datetime(2026, 12, 21, 7, tzinfo=timezone.utc)
    assert overdue_care_tasks(store, now=early) == []
    with pytest.raises(InvalidInputError):
        list_care_tasks(store, status="missed-ish")


def test_complete_medication_snapshots_dose_and_weight(store: Store) -> None:
    seed_active_care_plan(store, weight_g=1000)
    generate(store)
    done = complete_care_task(store, actor="ada", task_id=3, completed_by_slug="vera-vet")
    assert done.status == "done"
    assert done.dose_milli_mg == 500
    assert done.weight_g == 1000
    assert done.completed_by_slug == "vera-vet"
    with pytest.raises(StateTransitionError):
        complete_care_task(store, actor="ada", task_id=3, completed_by_slug="vera-vet")


def test_complete_medication_requires_qualification(store: Store) -> None:
    seed_active_care_plan(store)
    make_person(store, name="Ken Keeper", email="ken@example.org", role="keeper")
    generate(store)
    with pytest.raises(PermissionRuleError):
        complete_care_task(store, actor="ada", task_id=3, completed_by_slug="ken-keeper")
    feeding = complete_care_task(store, actor="ada", task_id=1, completed_by_slug="ken-keeper")
    assert feeding.status == "done"
    assert feeding.dose_milli_mg is None


def test_skip_task_requires_reason_and_pending_state(store: Store) -> None:
    seed_active_care_plan(store)
    generate(store)
    with pytest.raises(InvalidInputError):
        skip_care_task(store, actor="ada", task_id=1, reason=" ")
    skipped = skip_care_task(store, actor="ada", task_id=1, reason="Refused food")
    assert (skipped.status, skipped.skip_reason) == ("skipped", "Refused food")
    with pytest.raises(StateTransitionError):
        skip_care_task(store, actor="ada", task_id=1, reason="Again")
    with pytest.raises(NotFoundError):
        skip_care_task(store, actor="ada", task_id=99, reason="Ghost")
