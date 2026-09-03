from datetime import date

import pytest

from helpers import make_patient, make_species, seed_active_care_plan
from rookery.care_tasks import generate_care_tasks, get_care_task
from rookery.errors import ConflictError, InvalidInputError, NotFoundError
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
