"""Diet supplements: dose validation and duplicate refusal."""

from __future__ import annotations

import pytest

from helpers import seed_kite_and_aviary
from rookery.diet_plans import create_diet_plan
from rookery.diet_supplements import add_diet_supplement, list_diet_supplements
from rookery.errors import ConflictError, InvalidInputError
from rookery.store import Store


@pytest.fixture()
def plan_store(store: Store) -> Store:
    seed_kite_and_aviary(store)
    create_diet_plan(store, actor="ada", species_slug="red-kite", name="Kite recovery")
    return store


def _add(store: Store, **overrides: object) -> object:
    values: dict[str, object] = {
        "actor": "ada",
        "plan_slug": "kite-recovery",
        "name": "Calcium",
        "dose_milli": 250,
        "unit": "gram",
        "frequency": "daily",
    }
    values.update(overrides)
    return add_diet_supplement(store, **values)  # type: ignore[arg-type]


def test_add_and_list_supplement(plan_store: Store) -> None:
    supplement = _add(plan_store)
    assert supplement.dose_milli == 250  # type: ignore[attr-defined]
    assert [row.name for row in list_diet_supplements(plan_store, "kite-recovery")] == ["Calcium"]


def test_supplement_refusals(plan_store: Store) -> None:
    _add(plan_store)
    with pytest.raises(ConflictError):
        _add(plan_store)
    with pytest.raises(InvalidInputError):
        _add(plan_store, name="Iron", frequency="hourly")
    with pytest.raises(InvalidInputError):
        _add(plan_store, name="Iron", dose_milli=0)
