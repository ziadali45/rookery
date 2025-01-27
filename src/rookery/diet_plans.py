"""Diet plans per species: the ration template feeding is judged by.

A plan names a species and carries food items in milli-grams per
kilogram of bodyweight plus supplements, so a daily ration is exact
integer arithmetic from the patient's current weight, never a float.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime

from rookery.errors import NotFoundError
from rookery.records import DictRecord, list_records, row_record
from rookery.slug_entities import SlugEntity
from rookery.store import Store
from rookery.validation import require_actor, require_name, slugify, stamp_now

_SELECT = (
    "SELECT diet_plans.*, species.slug AS species_slug FROM diet_plans"
    " JOIN species ON species.id = diet_plans.species_id"
)


@dataclass(frozen=True)
class DietPlan(DictRecord):
    id: int
    slug: str
    species_slug: str
    name: str
    notes: str
    active: bool
    created_at: str
    updated_at: str


DIET_PLANS = SlugEntity(
    table="diet_plans", label="diet plan", entity="diet_plan", record_type=DietPlan
)


def require_species_id(conn: sqlite3.Connection, slug: str) -> int:
    """Live species id for a slug; archived species take no new plans."""
    row = conn.execute(
        "SELECT id FROM species WHERE slug = ? AND archived_at IS NULL", (slug,)
    ).fetchone()
    if row is None:
        raise NotFoundError(f"no such species: {slug}")
    return int(row["id"])


def create_diet_plan(
    store: Store,
    *,
    actor: str,
    species_slug: str,
    name: str,
    notes: str = "",
    now: datetime | None = None,
) -> DietPlan:
    actor = require_actor(actor)
    name = require_name(name)
    slug = slugify(name)
    values = {"slug": slug, "name": name, "notes": notes.strip()}
    DIET_PLANS.create_row(
        store,
        actor=actor,
        slug=slug,
        values=values,
        detail=f"species={species_slug}",
        now=now,
        check=lambda conn: {"species_id": require_species_id(conn, species_slug)},
    )
    return get_diet_plan(store, slug)


def get_diet_plan(store: Store, slug: str) -> DietPlan:
    row = store.connection.execute(f"{_SELECT} WHERE diet_plans.slug = ?", (slug,)).fetchone()
    if row is None:
        raise NotFoundError(f"no such diet plan: {slug}")
    return row_record(DietPlan, row)


def require_diet_plan(conn: sqlite3.Connection, slug: str) -> sqlite3.Row:
    return DIET_PLANS.require_row(conn, slug)


def list_diet_plans(
    store: Store, *, species_slug: str | None = None, active_only: bool = False
) -> list[DietPlan]:
    return list_records(
        store.connection,
        DietPlan,
        f"{_SELECT} WHERE (? IS NULL OR species.slug = ?)"
        " AND (? = 0 OR diet_plans.active = 1) ORDER BY diet_plans.name, diet_plans.id",
        (species_slug, species_slug, int(active_only)),
    )


def set_diet_plan_active(
    store: Store, *, actor: str, slug: str, active: bool, now: datetime | None = None
) -> DietPlan:
    actor = require_actor(actor)
    with store.transaction() as conn:
        require_diet_plan(conn, slug)
        conn.execute(
            "UPDATE diet_plans SET active = ?, updated_at = ? WHERE slug = ?",
            (int(active), stamp_now(now), slug),
        )
        store.audit(actor, "activate" if active else "deactivate", "diet_plan", slug, "", now)
    return get_diet_plan(store, slug)
