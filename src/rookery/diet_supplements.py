"""Supplements on a diet plan: exact milli-unit doses, stated rhythm."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from rookery.diet_plans import require_diet_plan
from rookery.errors import ConflictError
from rookery.records import DictRecord, list_records
from rookery.store import Store, insert_row
from rookery.validation import (
    require_actor,
    require_choice,
    require_name,
    require_positive_int,
    stamp_now,
)

SUPPLEMENT_FREQUENCIES = ("daily", "alternate-days", "weekly", "with-each-feed")
_SELECT = (
    "SELECT diet_supplements.*, diet_plans.slug AS plan_slug FROM diet_supplements"
    " JOIN diet_plans ON diet_plans.id = diet_supplements.plan_id"
)


@dataclass(frozen=True)
class DietSupplement(DictRecord):
    id: int
    plan_slug: str
    name: str
    dose_milli: int
    unit: str
    frequency: str
    created_at: str


def add_diet_supplement(
    store: Store,
    *,
    actor: str,
    plan_slug: str,
    name: str,
    dose_milli: int,
    unit: str,
    frequency: str,
    now: datetime | None = None,
) -> DietSupplement:
    actor = require_actor(actor)
    name = require_name(name)
    unit = require_name(unit, field="unit")
    require_positive_int(dose_milli, field="dose_milli")
    require_choice(frequency, SUPPLEMENT_FREQUENCIES, field="frequency")
    with store.transaction() as conn:
        plan = require_diet_plan(conn, plan_slug)
        clash = conn.execute(
            "SELECT id FROM diet_supplements WHERE plan_id = ? AND name = ?",
            (int(plan["id"]), name),
        ).fetchone()
        if clash is not None:
            raise ConflictError(f"diet supplement already exists: {plan_slug}/{name}")
        values = {"plan_id": int(plan["id"]), "name": name, "dose_milli": dose_milli}
        supplement_id = insert_row(
            conn,
            "diet_supplements",
            {**values, "unit": unit, "frequency": frequency, "created_at": stamp_now(now)},
        )
        store.audit(actor, "diet-supplement:add", "diet_plan", plan_slug, name, now)
    rows = list_diet_supplements(store, plan_slug)
    return next(row for row in rows if row.id == supplement_id)


def list_diet_supplements(store: Store, plan_slug: str) -> list[DietSupplement]:
    require_diet_plan(store.connection, plan_slug)
    return list_records(
        store.connection,
        DietSupplement,
        f"{_SELECT} WHERE diet_plans.slug = ? ORDER BY diet_supplements.name, diet_supplements.id",
        (plan_slug,),
    )
