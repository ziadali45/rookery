"""Diet plans: creation rules, listing filters, activation."""

from __future__ import annotations

import pytest

from helpers import make_species
from rookery.diet_plans import create_diet_plan, list_diet_plans, set_diet_plan_active
from rookery.errors import ConflictError, NotFoundError
from rookery.store import Store


def test_create_and_list_diet_plan(seeded_store: Store) -> None:
    plan = create_diet_plan(
        seeded_store,
        actor="ada",
        species_slug="red-kite",
        name="Kite recovery",
        notes="  high protein ",
    )
    assert plan.slug == "kite-recovery"
    assert plan.species_slug == "red-kite"
    assert plan.notes == "high protein"
    assert plan.active is True
    assert [item.slug for item in list_diet_plans(seeded_store)] == ["kite-recovery"]
    assert list_diet_plans(seeded_store, species_slug="barn-owl") == []


def test_diet_plan_refusals(seeded_store: Store) -> None:
    create_diet_plan(seeded_store, actor="ada", species_slug="red-kite", name="Kite recovery")
    with pytest.raises(ConflictError):
        create_diet_plan(seeded_store, actor="ada", species_slug="red-kite", name="Kite recovery")
    with pytest.raises(NotFoundError):
        create_diet_plan(seeded_store, actor="ada", species_slug="ghost", name="Ghost diet")


def test_deactivated_plan_leaves_active_list(seeded_store: Store) -> None:
    make_species(seeded_store, name="Barn owl", diet_class="carnivore", habitat="aviary")
    create_diet_plan(seeded_store, actor="ada", species_slug="red-kite", name="Kite recovery")
    create_diet_plan(seeded_store, actor="ada", species_slug="barn-owl", name="Owl maintenance")
    retired = set_diet_plan_active(seeded_store, actor="ada", slug="kite-recovery", active=False)
    assert retired.active is False
    active = list_diet_plans(seeded_store, active_only=True)
    assert [plan.slug for plan in active] == ["owl-maintenance"]
    with pytest.raises(NotFoundError):
        set_diet_plan_active(seeded_store, actor="ada", slug="ghost", active=True)
