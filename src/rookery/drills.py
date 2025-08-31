"""Safety drills: an append-only log with derived currency.

Each drill kind has a maximum interval; whether the centre is
current for that kind is derived from the latest drill date.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from rookery.people import ROLES, require_active_person
from rookery.records import DictRecord, get_by_id, list_records
from rookery.store import Store, create_child_row, require_key_free
from rookery.validation import (
    current_moment,
    require_actor,
    require_choice,
    require_not_future_date,
    require_positive_int,
    require_slug,
)

DRILL_KINDS = ("fire", "evacuation", "chemical-spill", "animal-escape", "first-aid")
DRILL_OUTCOMES = ("pass", "needs-work", "fail")
DRILL_INTERVAL_DAYS = {
    "fire": 180,
    "evacuation": 180,
    "chemical-spill": 365,
    "animal-escape": 365,
    "first-aid": 365,
}

_SELECT = (
    "SELECT safety_drills.id, safety_drills.code, safety_drills.kind,"
    " safety_drills.held_on, safety_drills.participants,"
    " safety_drills.duration_minutes, safety_drills.outcome,"
    " people.slug AS lead_slug, safety_drills.notes, safety_drills.created_at"
    " FROM safety_drills JOIN people ON people.id = safety_drills.lead_id"
)


@dataclass(frozen=True)
class SafetyDrill(DictRecord):
    id: int
    code: str
    kind: str
    held_on: str
    participants: int
    duration_minutes: int
    outcome: str
    lead_slug: str
    notes: str
    created_at: str


def record_drill(
    store: Store,
    *,
    actor: str,
    code: str,
    kind: str,
    held_on: date,
    participants: int,
    duration_minutes: int,
    outcome: str,
    lead_slug: str,
    notes: str = "",
    now: datetime | None = None,
) -> SafetyDrill:
    actor = require_actor(actor)
    code = require_slug(code, field="drill code")
    require_choice(kind, DRILL_KINDS, field="kind")
    require_choice(outcome, DRILL_OUTCOMES, field="outcome")
    require_positive_int(participants, field="participants")
    require_positive_int(duration_minutes, field="duration_minutes")
    require_not_future_date(held_on, current_moment(now), field="held_on")

    def check(conn: sqlite3.Connection) -> dict[str, object]:
        require_key_free(conn, "safety_drills", "code", code, label="drill")
        person = require_active_person(conn, lead_slug, roles=frozenset(ROLES), label="drill lead")
        return {"lead_id": int(person["id"])}

    drill_id = create_child_row(
        store,
        "safety_drills",
        {
            "code": code,
            "kind": kind,
            "held_on": held_on.isoformat(),
            "participants": participants,
            "duration_minutes": duration_minutes,
            "outcome": outcome,
            "notes": notes.strip(),
        },
        actor=actor,
        action="drill:record",
        entity="safety_drill",
        entity_id=code,
        detail=f"{kind} {outcome}",
        now=now,
        check=check,
    )
    return get_by_id(
        store.connection,
        SafetyDrill,
        _SELECT,
        table="safety_drills",
        label="drill",
        record_id=drill_id,
    )


def list_drills(store: Store, *, kind: str | None = None) -> list[SafetyDrill]:
    if kind is not None:
        require_choice(kind, DRILL_KINDS, field="kind")
    return list_records(
        store.connection,
        SafetyDrill,
        f"{_SELECT} WHERE (? IS NULL OR safety_drills.kind = ?)"
        " ORDER BY safety_drills.held_on, safety_drills.id",
        (kind, kind),
    )


@dataclass(frozen=True)
class DrillCurrency(DictRecord):
    kind: str
    last_held_on: str | None
    next_due_on: str | None
    state: str


def drill_currency(store: Store, *, as_of: date) -> list[DrillCurrency]:
    """Per-kind currency: current, due-soon, overdue, or never held."""
    rows: list[DrillCurrency] = []
    for kind in DRILL_KINDS:
        drills = list_drills(store, kind=kind)
        if not drills:
            rows.append(DrillCurrency(kind, None, None, "never"))
            continue
        last = max(drill.held_on for drill in drills)
        due = date.fromisoformat(last) + timedelta(days=DRILL_INTERVAL_DAYS[kind])
        if as_of > due:
            state = "overdue"
        elif (due - as_of).days <= 30:
            state = "due-soon"
        else:
            state = "current"
        rows.append(DrillCurrency(kind, last, due.isoformat(), state))
    return rows
