"""Invasive species control log per grounds zone.

Treatment opens a case with a follow-up date; monitoring and
clearance are explicit transitions, and cleared cases keep their
history instead of being deleted.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import InvalidInputError, StateTransitionError
from rookery.grounds_zones import ZONES, get_zone
from rookery.records import DictRecord, fetch_record, list_records
from rookery.store import Store, create_child_row
from rookery.transitions import transition_id_status
from rookery.validation import (
    require_actor,
    require_choice,
    require_name,
    require_positive_int,
    stamp_now,
)

CONTROL_METHODS = ("pulling", "cutting", "grazing", "herbicide", "smothering", "trapping")
CONTROL_STATUSES = ("open", "monitoring", "cleared")

_TRANSITIONS: dict[str, frozenset[str]] = {
    "open": frozenset({"monitoring", "cleared"}),
    "monitoring": frozenset({"open", "cleared"}),
    "cleared": frozenset(),
}

_SELECT = (
    "SELECT invasive_control.id, grounds_zones.slug AS zone_slug,"
    " invasive_control.species_name, invasive_control.method,"
    " invasive_control.treated_on, invasive_control.area_sqm,"
    " invasive_control.follow_up_due_on, invasive_control.status,"
    " invasive_control.cleared_on, invasive_control.notes,"
    " invasive_control.created_at, invasive_control.updated_at"
    " FROM invasive_control"
    " JOIN grounds_zones ON grounds_zones.id = invasive_control.zone_id"
)


@dataclass(frozen=True)
class InvasiveCase(DictRecord):
    id: int
    zone_slug: str
    species_name: str
    method: str
    treated_on: str
    area_sqm: int
    follow_up_due_on: str
    status: str
    cleared_on: str | None
    notes: str
    created_at: str
    updated_at: str


def _get_case(store: Store, case_id: int) -> InvasiveCase:
    return fetch_record(
        store.connection,
        InvasiveCase,
        f"{_SELECT} WHERE invasive_control.id = ?",
        (case_id,),
        label="invasive case",
        key=case_id,
    )


def record_treatment(
    store: Store,
    *,
    actor: str,
    zone_slug: str,
    species_name: str,
    method: str,
    treated_on: date,
    area_sqm: int,
    follow_up_due_on: date,
    notes: str = "",
    now: datetime | None = None,
) -> InvasiveCase:
    actor = require_actor(actor)
    species = require_name(species_name, field="species_name")
    require_choice(method, CONTROL_METHODS, field="method")
    require_positive_int(area_sqm, field="area_sqm")
    if follow_up_due_on <= treated_on:
        raise InvalidInputError("follow_up_due_on must be after treated_on")

    def check(conn: sqlite3.Connection) -> dict[str, object]:
        zone = ZONES.require_row(conn, zone_slug)
        if str(zone["status"]) == "closed":
            raise StateTransitionError(f"grounds zone {zone_slug} is closed")
        if area_sqm > int(zone["area_sqm"]):
            raise InvalidInputError(f"area_sqm {area_sqm} exceeds zone area {zone['area_sqm']}")
        return {"zone_id": int(zone["id"]), "updated_at": stamp_now(now)}

    row_id = create_child_row(
        store,
        "invasive_control",
        {
            "species_name": species,
            "method": method,
            "treated_on": treated_on.isoformat(),
            "area_sqm": area_sqm,
            "follow_up_due_on": follow_up_due_on.isoformat(),
            "status": "open",
            "notes": notes.strip(),
        },
        actor=actor,
        action="invasive:treat",
        entity="grounds_zone",
        entity_id=zone_slug,
        detail=f"{species} {method} {area_sqm}sqm",
        now=now,
        check=check,
    )
    return _get_case(store, row_id)


def list_cases(
    store: Store, *, zone_slug: str | None = None, status: str | None = None
) -> list[InvasiveCase]:
    if zone_slug is not None:
        get_zone(store, zone_slug)
    if status is not None:
        require_choice(status, CONTROL_STATUSES, field="status")
    return list_records(
        store.connection,
        InvasiveCase,
        f"{_SELECT} WHERE (? IS NULL OR grounds_zones.slug = ?)"
        " AND (? IS NULL OR invasive_control.status = ?)"
        " ORDER BY invasive_control.follow_up_due_on, invasive_control.id",
        (zone_slug, zone_slug, status, status),
    )


def change_case_status(
    store: Store,
    *,
    actor: str,
    case_id: int,
    new_status: str,
    on: date | None = None,
    now: datetime | None = None,
) -> InvasiveCase:
    if new_status == "cleared" and on is None:
        raise InvalidInputError("clearing a case needs the cleared date")
    if new_status != "cleared" and on is not None:
        raise InvalidInputError("only clearing takes a date")

    def guard(conn: sqlite3.Connection, row: sqlite3.Row) -> None:
        if on is not None and on.isoformat() < str(row["treated_on"]):
            raise InvalidInputError("cleared date is before treated_on")
        # Status moves with cleared_on so the pair check never sees
        # a half-moved row; the transition then stamps updated_at.
        conn.execute(
            "UPDATE invasive_control SET cleared_on = ?, status = ? WHERE id = ?",
            (on.isoformat() if on else None, new_status, case_id),
        )

    transition_id_status(
        store,
        table="invasive_control",
        label="invasive case",
        entity="invasive_case",
        actor=actor,
        row_id=case_id,
        new_status=new_status,
        statuses=CONTROL_STATUSES,
        allowed=_TRANSITIONS,
        guard=guard,
        now=now,
    )
    return _get_case(store, case_id)
