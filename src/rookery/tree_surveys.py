"""Tree and hedge surveys per grounds zone.

Each survey is append-only; the latest one per zone carries the
next due date, so overdue woodland work is derived, not stored.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import InvalidInputError, StateTransitionError
from rookery.grounds_zones import ZONES, get_zone
from rookery.records import DictRecord, fetch_record, list_records
from rookery.store import Store, create_child_row, fetch_by_slug
from rookery.validation import require_actor, require_choice, require_non_negative_int

TREE_CONDITIONS = ("healthy", "stressed", "diseased", "dangerous")

_SELECT = (
    "SELECT tree_surveys.id, grounds_zones.slug AS zone_slug,"
    " tree_surveys.surveyed_on, people.slug AS surveyor_slug,"
    " tree_surveys.tree_count, tree_surveys.dead_count,"
    " tree_surveys.condition, tree_surveys.next_due_on,"
    " tree_surveys.notes, tree_surveys.created_at"
    " FROM tree_surveys"
    " JOIN grounds_zones ON grounds_zones.id = tree_surveys.zone_id"
    " JOIN people ON people.id = tree_surveys.surveyor_id"
)


@dataclass(frozen=True)
class TreeSurvey(DictRecord):
    id: int
    zone_slug: str
    surveyed_on: str
    surveyor_slug: str
    tree_count: int
    dead_count: int
    condition: str
    next_due_on: str
    notes: str
    created_at: str


def record_tree_survey(
    store: Store,
    *,
    actor: str,
    zone_slug: str,
    surveyed_on: date,
    surveyor_slug: str,
    tree_count: int,
    dead_count: int,
    condition: str,
    next_due_on: date,
    notes: str = "",
    now: datetime | None = None,
) -> TreeSurvey:
    actor = require_actor(actor)
    require_choice(condition, TREE_CONDITIONS, field="condition")
    require_non_negative_int(tree_count, field="tree_count")
    require_non_negative_int(dead_count, field="dead_count")
    if dead_count > tree_count:
        raise InvalidInputError(f"dead_count {dead_count} exceeds tree_count {tree_count}")
    if next_due_on <= surveyed_on:
        raise InvalidInputError("next_due_on must be after surveyed_on")

    def check(conn: sqlite3.Connection) -> dict[str, object]:
        zone = ZONES.require_row(conn, zone_slug)
        if str(zone["status"]) == "closed":
            raise StateTransitionError(f"grounds zone {zone_slug} is closed")
        surveyor = fetch_by_slug(conn, "people", surveyor_slug, label="person")
        return {"zone_id": int(zone["id"]), "surveyor_id": int(surveyor["id"])}

    row_id = create_child_row(
        store,
        "tree_surveys",
        {
            "surveyed_on": surveyed_on.isoformat(),
            "tree_count": tree_count,
            "dead_count": dead_count,
            "condition": condition,
            "next_due_on": next_due_on.isoformat(),
            "notes": notes.strip(),
        },
        actor=actor,
        action="tree:survey",
        entity="grounds_zone",
        entity_id=zone_slug,
        detail=f"{condition} trees={tree_count} dead={dead_count}",
        now=now,
        check=check,
    )
    return fetch_record(
        store.connection,
        TreeSurvey,
        f"{_SELECT} WHERE tree_surveys.id = ?",
        (row_id,),
        label="tree survey",
        key=row_id,
    )


def list_tree_surveys(store: Store, *, zone_slug: str | None = None) -> list[TreeSurvey]:
    if zone_slug is not None:
        get_zone(store, zone_slug)
    return list_records(
        store.connection,
        TreeSurvey,
        f"{_SELECT} WHERE (? IS NULL OR grounds_zones.slug = ?)"
        " ORDER BY tree_surveys.surveyed_on DESC, tree_surveys.id DESC",
        (zone_slug, zone_slug),
    )
