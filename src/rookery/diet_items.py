"""Food items on a diet plan, in milli-grams per kilogram."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from rookery.diet_plans import require_diet_plan
from rookery.errors import ConflictError
from rookery.records import DictRecord, list_records
from rookery.store import Store, insert_row
from rookery.validation import require_actor, require_name, require_positive_int, stamp_now

_SELECT = (
    "SELECT diet_items.*, diet_plans.slug AS plan_slug FROM diet_items"
    " JOIN diet_plans ON diet_plans.id = diet_items.plan_id"
)


@dataclass(frozen=True)
class DietItem(DictRecord):
    id: int
    plan_slug: str
    food_name: str
    grams_per_kg_milli: int
    created_at: str


def add_diet_item(
    store: Store,
    *,
    actor: str,
    plan_slug: str,
    food_name: str,
    grams_per_kg_milli: int,
    now: datetime | None = None,
) -> DietItem:
    actor = require_actor(actor)
    food_name = require_name(food_name, field="food_name")
    require_positive_int(grams_per_kg_milli, field="grams_per_kg_milli")
    with store.transaction() as conn:
        plan = require_diet_plan(conn, plan_slug)
        clash = conn.execute(
            "SELECT id FROM diet_items WHERE plan_id = ? AND food_name = ?",
            (int(plan["id"]), food_name),
        ).fetchone()
        if clash is not None:
            raise ConflictError(f"diet item already exists: {plan_slug}/{food_name}")
        values = {"plan_id": int(plan["id"]), "food_name": food_name}
        item_id = insert_row(
            conn,
            "diet_items",
            {**values, "grams_per_kg_milli": grams_per_kg_milli, "created_at": stamp_now(now)},
        )
        store.audit(actor, "diet-item:add", "diet_plan", plan_slug, food_name, now)
    rows = list_diet_items(store, plan_slug)
    return next(item for item in rows if item.id == item_id)


def list_diet_items(store: Store, plan_slug: str) -> list[DietItem]:
    require_diet_plan(store.connection, plan_slug)
    return list_records(
        store.connection,
        DietItem,
        f"{_SELECT} WHERE diet_plans.slug = ? ORDER BY diet_items.food_name, diet_items.id",
        (plan_slug,),
    )
