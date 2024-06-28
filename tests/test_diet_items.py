"""Diet items: exact per-kilogram amounts and duplicate refusal."""

from __future__ import annotations

import pytest

from helpers import seed_kite_and_aviary
from rookery.diet_items import add_diet_item, list_diet_items
from rookery.diet_plans import create_diet_plan
from rookery.errors import ConflictError, InvalidInputError, NotFoundError
from rookery.store import Store


@pytest.fixture()
def plan_store(store: Store) -> Store:
    seed_kite_and_aviary(store)
    create_diet_plan(store, actor="ada", species_slug="red-kite", name="Kite recovery")
    return store


def test_add_and_list_items(plan_store: Store) -> None:
    item = add_diet_item(
        plan_store,
        actor="ada",
        plan_slug="kite-recovery",
        food_name="Mouse",
        grams_per_kg_milli=50000,
    )
    assert item.plan_slug == "kite-recovery"
    assert item.grams_per_kg_milli == 50000
    add_diet_item(
        plan_store,
        actor="ada",
        plan_slug="kite-recovery",
        food_name="Chick",
        grams_per_kg_milli=20000,
    )
    assert [row.food_name for row in list_diet_items(plan_store, "kite-recovery")] == [
        "Chick",
        "Mouse",
    ]


def test_item_refusals(plan_store: Store) -> None:
    add_diet_item(
        plan_store, actor="ada", plan_slug="kite-recovery", food_name="Mouse", grams_per_kg_milli=1
    )
    with pytest.raises(ConflictError):
        add_diet_item(
            plan_store,
            actor="ada",
            plan_slug="kite-recovery",
            food_name="Mouse",
            grams_per_kg_milli=2,
        )
    with pytest.raises(InvalidInputError):
        add_diet_item(
            plan_store,
            actor="ada",
            plan_slug="kite-recovery",
            food_name="Rat",
            grams_per_kg_milli=0,
        )
    with pytest.raises(NotFoundError):
        list_diet_items(plan_store, "ghost")
