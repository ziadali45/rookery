"""Daily ration: exact scaling, half-up rounding, loud refusals."""

from __future__ import annotations

import pytest

from helpers import make_patient, seed_kite_and_aviary
from rookery.diet_items import add_diet_item
from rookery.diet_plans import create_diet_plan, set_diet_plan_active
from rookery.diet_rations import daily_ration
from rookery.errors import InvalidInputError, StateTransitionError
from rookery.store import Store


@pytest.fixture()
def ration_store(store: Store) -> Store:
    seed_kite_and_aviary(store)
    make_patient(store, weight_g=2000)
    create_diet_plan(store, actor="ada", species_slug="red-kite", name="Kite recovery")
    add_diet_item(
        store, actor="ada", plan_slug="kite-recovery", food_name="Mouse", grams_per_kg_milli=50000
    )
    add_diet_item(
        store, actor="ada", plan_slug="kite-recovery", food_name="Chick", grams_per_kg_milli=12345
    )
    return store


def test_ration_scales_by_current_weight(ration_store: Store) -> None:
    ration = daily_ration(ration_store, "kite-001", "kite-recovery")
    assert ration.weight_g == 2000
    by_food = {line.food_name: line.ration_milli_g for line in ration.lines}
    assert by_food == {"Mouse": 100000, "Chick": 24690}
    assert ration.total_milli_g == 124690
    assert ration.to_dict()["total_milli_g"] == 124690


def test_ration_refuses_unknown_weight_and_inactive_plan(ration_store: Store) -> None:
    make_patient(ration_store, code="kite-002", name="Unweighed")
    with pytest.raises(InvalidInputError):
        daily_ration(ration_store, "kite-002", "kite-recovery")
    set_diet_plan_active(ration_store, actor="ada", slug="kite-recovery", active=False)
    with pytest.raises(StateTransitionError):
        daily_ration(ration_store, "kite-001", "kite-recovery")
