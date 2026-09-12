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
from rookery.store import Store, fetch_by_slug, insert_row, require_slug_free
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
    stamp = stamp_now(now)
    with store.transaction() as conn:
        species_id = require_species_id(conn, species_slug)
        require_slug_free(conn, "diet_plans", slug, label="diet plan")
        values = {"slug": slug, "species_id": species_id, "name": name, "notes": notes.strip()}
        insert_row(conn, "diet_plans", {**values, "created_at": stamp, "updated_at": stamp})
        store.audit(actor, "create", "diet_plan", slug, f"species={species_slug}", now)
    return get_diet_plan(store, slug)


def get_diet_plan(store: Store, slug: str) -> DietPlan:
    row = store.connection.execute(f"{_SELECT} WHERE diet_plans.slug = ?", (slug,)).fetchone()
    if row is None:
        raise NotFoundError(f"no such diet plan: {slug}")
    return row_record(DietPlan, row)


def require_diet_plan(conn: sqlite3.Connection, slug: str) -> sqlite3.Row:
    return fetch_by_slug(conn, "diet_plans", slug, label="diet plan")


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
