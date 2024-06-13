"""Prevention schedules: vaccination and deworming intervals per species.

A rule states how often a product repeats and how many grace days a
dose may slip before it counts overdue. Due dates are derived from
administration history, never stored, so they cannot drift.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from rookery.errors import ConflictError
from rookery.records import DictRecord, list_records, row_record
from rookery.store import Store, fetch_by_slug, insert_row
from rookery.validation import (
    require_actor,
    require_choice,
    require_name,
    require_non_negative_int,
    require_positive_int,
    stamp_now,
)

PREVENTION_KINDS = ("vaccination", "deworming")
_SELECT = (
    "SELECT prevention_rules.*, species.slug AS species_slug FROM prevention_rules"
    " JOIN species ON species.id = prevention_rules.species_id"
)


@dataclass(frozen=True)
class PreventionRule(DictRecord):
    id: int
    species_slug: str
    kind: str
    product_name: str
    interval_days: int
    grace_days: int
    created_at: str
    updated_at: str


def create_prevention_rule(
    store: Store,
    *,
    actor: str,
    species_slug: str,
    kind: str,
    product_name: str,
    interval_days: int,
    grace_days: int = 0,
    now: datetime | None = None,
) -> PreventionRule:
    actor = require_actor(actor)
    require_choice(kind, PREVENTION_KINDS, field="kind")
    product_name = require_name(product_name, field="product_name")
    require_positive_int(interval_days, field="interval_days")
    require_non_negative_int(grace_days, field="grace_days")
    stamp = stamp_now(now)
    with store.transaction() as conn:
        species_id = int(fetch_by_slug(conn, "species", species_slug, label="species")["id"])
        taken = conn.execute(
            "SELECT id FROM prevention_rules"
            " WHERE species_id = ? AND kind = ? AND product_name = ?",
            (species_id, kind, product_name),
        ).fetchone()
        if taken is not None:
            raise ConflictError(f"{kind} rule already exists: {species_slug}/{product_name}")
        rule_id = insert_row(
            conn,
            "prevention_rules",
            {
                "species_id": species_id,
                "kind": kind,
                "product_name": product_name,
                "interval_days": interval_days,
                "grace_days": grace_days,
                "created_at": stamp,
                "updated_at": stamp,
            },
        )
        store.audit(
            actor=actor,
            action="create",
            entity="prevention_rule",
            entity_id=f"{species_slug}/{product_name}",
            now=now,
        )
    row = store.connection.execute(
        f"{_SELECT} WHERE prevention_rules.id = ?", (rule_id,)
    ).fetchone()
    return row_record(PreventionRule, row)


def list_prevention_rules(store: Store, *, species_slug: str | None = None) -> list[PreventionRule]:
    return list_records(
        store.connection,
        PreventionRule,
        f"{_SELECT} WHERE (? IS NULL OR species.slug = ?)"
        " ORDER BY species.slug, prevention_rules.kind, prevention_rules.product_name",
        (species_slug, species_slug),
    )
