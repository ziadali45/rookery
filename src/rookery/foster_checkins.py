"""Foster check-ins: the centre keeps eyes on placed patients.

A check-in is due every fourteen days from placement start or the
last recorded check-in, whichever is later. Overdue is derived from
that rule on the day asked, never stored, so it cannot go stale.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from rookery.errors import InvalidInputError, NotFoundError, StateTransitionError
from rookery.records import DictRecord, list_records
from rookery.store import Store, create_child_row
from rookery.validation import require_actor

CHECKIN_INTERVAL_DAYS = 14


@dataclass(frozen=True)
class FosterCheckin(DictRecord):
    id: int
    placement_id: int
    checked_on: str
    notes: str
    created_at: str


@dataclass(frozen=True)
class OverdueCheckin(DictRecord):
    placement_id: int
    patient_code: str
    carer_slug: str
    last_checked_on: str | None
    due_on: str
    days_overdue: int


def record_checkin(
    store: Store,
    *,
    actor: str,
    placement_id: int,
    checked_on: date,
    notes: str = "",
    now: datetime | None = None,
) -> FosterCheckin:
    actor = require_actor(actor)

    def check(conn: sqlite3.Connection) -> dict[str, object]:
        row = conn.execute(
            "SELECT * FROM foster_placements WHERE id = ?", (placement_id,)
        ).fetchone()
        if row is None:
            raise NotFoundError(f"no such foster placement: {placement_id}")
        if str(row["status"]) != "active":
            raise StateTransitionError(
                f"foster placement {placement_id} is {row['status']}; check-ins need active"
            )
        if checked_on.isoformat() < str(row["starts_on"]):
            raise InvalidInputError(
                f"check-in {checked_on} is before placement start {row['starts_on']}"
            )
        return {}

    checkin_id = create_child_row(
        store,
        "foster_checkins",
        {
            "placement_id": placement_id,
            "checked_on": checked_on.isoformat(),
            "notes": notes.strip(),
        },
        actor=actor,
        action="check-in",
        entity="foster_placement",
        entity_id=str(placement_id),
        now=now,
        check=check,
    )
    rows = list_checkins(store, placement_id)
    return next(row for row in rows if row.id == checkin_id)


def list_checkins(store: Store, placement_id: int) -> list[FosterCheckin]:
    return list_records(
        store.connection,
        FosterCheckin,
        "SELECT * FROM foster_checkins WHERE placement_id = ? ORDER BY checked_on, id",
        (placement_id,),
    )


def overdue_checkins(store: Store, *, as_of: date) -> list[OverdueCheckin]:
    """Active placements whose next check-in fell due before as_of."""
    rows = store.connection.execute(
        "SELECT foster_placements.id AS placement_id, patients.code AS patient_code,"
        " foster_carers.slug AS carer_slug, foster_placements.starts_on AS starts_on,"
        " MAX(foster_checkins.checked_on) AS last_checked_on"
        " FROM foster_placements"
        " JOIN patients ON patients.id = foster_placements.patient_id"
        " JOIN foster_carers ON foster_carers.id = foster_placements.carer_id"
        " LEFT JOIN foster_checkins ON foster_checkins.placement_id = foster_placements.id"
        " WHERE foster_placements.status = 'active'"
        " GROUP BY foster_placements.id"
        " ORDER BY foster_placements.starts_on, foster_placements.id"
    ).fetchall()
    overdue: list[OverdueCheckin] = []
    for row in rows:
        last = row["last_checked_on"]
        base = date.fromisoformat(str(last)) if last else date.fromisoformat(str(row["starts_on"]))
        due = base + timedelta(days=CHECKIN_INTERVAL_DAYS)
        if as_of > due:
            overdue.append(
                OverdueCheckin(
                    placement_id=int(row["placement_id"]),
                    patient_code=str(row["patient_code"]),
                    carer_slug=str(row["carer_slug"]),
                    last_checked_on=str(last) if last else None,
                    due_on=due.isoformat(),
                    days_overdue=(as_of - due).days,
                )
            )
    return overdue
