"""Shifts: who is on duty, in what role, and whether cover is enough.

A shift belongs to one active person and carries the role they fill on
that shift, which may differ from their usual role. Overlapping shifts
for the same person conflict; the check re-reads inside the write
transaction so two schedulers cannot both book the same hours. No shift
may exceed sixteen hours: fatigue is a welfare risk for animals and
people alike, so the limit is a rule, not a guideline.
"""

from __future__ import annotations

import sqlite3
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone

from rookery.errors import (
    ConflictError,
    InvalidInputError,
    NotFoundError,
    StateTransitionError,
)
from rookery.people import ROLES
from rookery.store import Store
from rookery.validation import (
    format_timestamp,
    parse_date,
    require_actor,
    require_choice,
    require_name,
)

SHIFT_STATUSES = ("scheduled", "cancelled")
MAX_SHIFT_LENGTH = timedelta(hours=16)


@dataclass(frozen=True)
class Shift:
    id: int
    person_slug: str
    role: str
    starts_at: str
    ends_at: str
    status: str
    cancel_reason: str
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


_SELECT = (
    "SELECT shifts.*, people.slug AS person_slug FROM shifts"
    " JOIN people ON people.id = shifts.person_id"
)


def _from_row(row: sqlite3.Row) -> Shift:
    return Shift(
        id=int(row["id"]),
        person_slug=str(row["person_slug"]),
        role=str(row["role"]),
        starts_at=str(row["starts_at"]),
        ends_at=str(row["ends_at"]),
        status=str(row["status"]),
        cancel_reason=str(row["cancel_reason"]),
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
    )


def get_shift(store: Store, shift_id: int) -> Shift:
    row = store.connection.execute(f"{_SELECT} WHERE shifts.id = ?", (shift_id,)).fetchone()
    if row is None:
        raise NotFoundError(f"no such shift: {shift_id}")
    return _from_row(row)


def schedule_shift(
    store: Store,
    *,
    actor: str,
    person_slug: str,
    role: str,
    starts_at: datetime,
    ends_at: datetime,
    now: datetime | None = None,
) -> Shift:
    actor = require_actor(actor)
    require_choice(role, ROLES, field="role")
    start_stamp = format_timestamp(starts_at)
    end_stamp = format_timestamp(ends_at)
    if ends_at <= starts_at:
        raise InvalidInputError(f"ends_at {end_stamp} must be after starts_at {start_stamp}")
    if ends_at - starts_at > MAX_SHIFT_LENGTH:
        raise InvalidInputError("a shift may not exceed 16 hours")
    stamp = format_timestamp(now if now is not None else datetime.now(timezone.utc))
    with store.transaction() as conn:
        person = conn.execute(
            "SELECT id, status FROM people WHERE slug = ?", (person_slug,)
        ).fetchone()
        if person is None:
            raise NotFoundError(f"no such person: {person_slug}")
        if str(person["status"]) != "active":
            raise ConflictError(
                f"person {person_slug} is {person['status']} and cannot take shifts"
            )
        overlap = conn.execute(
            "SELECT id FROM shifts WHERE person_id = ? AND status = 'scheduled'"
            " AND starts_at < ? AND ends_at > ? LIMIT 1",
            (int(person["id"]), end_stamp, start_stamp),
        ).fetchone()
        if overlap is not None:
            raise ConflictError(
                f"person {person_slug} already has shift {int(overlap['id'])}"
                " overlapping that window"
            )
        cursor = conn.execute(
            "INSERT INTO shifts"
            " (person_id, role, starts_at, ends_at, status, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, 'scheduled', ?, ?)",
            (int(person["id"]), role, start_stamp, end_stamp, stamp, stamp),
        )
        shift_id = int(cursor.lastrowid or 0)
        store.audit(
            actor=actor,
            action="shift:schedule",
            entity="person",
            entity_id=person_slug,
            detail=f"shift={shift_id} role={role} {start_stamp} to {end_stamp}",
            now=now,
        )
    return get_shift(store, shift_id)


def list_shifts(
    store: Store,
    *,
    person_slug: str | None = None,
    on_date: str | None = None,
    status: str | None = None,
) -> list[Shift]:
    """Shifts filtered by person, start date (UTC), and status."""
    if status is not None:
        require_choice(status, SHIFT_STATUSES, field="status")
    if on_date is not None:
        # Validate the date shape; the prefix match below does the rest.
        parse_date(on_date, field="date")
    rows = store.connection.execute(
        f"{_SELECT}"
        " WHERE (? IS NULL OR people.slug = ?)"
        " AND (? IS NULL OR substr(shifts.starts_at, 1, 10) = ?)"
        " AND (? IS NULL OR shifts.status = ?)"
        " ORDER BY shifts.starts_at, shifts.id",
        (person_slug, person_slug, on_date, on_date, status, status),
    ).fetchall()
    return [_from_row(row) for row in rows]


def cancel_shift(
    store: Store, *, actor: str, shift_id: int, reason: str, now: datetime | None = None
) -> Shift:
    """Cancel a scheduled shift; the reason is required and audited.

    A cancelled shift frees its window, so the same person can be
    scheduled again over those hours.
    """
    actor = require_actor(actor)
    reason = require_name(reason, field="cancel reason")
    stamp = format_timestamp(now if now is not None else datetime.now(timezone.utc))
    with store.transaction() as conn:
        row = conn.execute(
            "SELECT shifts.status, people.slug AS person_slug FROM shifts"
            " JOIN people ON people.id = shifts.person_id WHERE shifts.id = ?",
            (shift_id,),
        ).fetchone()
        if row is None:
            raise NotFoundError(f"no such shift: {shift_id}")
        if str(row["status"]) != "scheduled":
            raise StateTransitionError(f"shift {shift_id} is already {row['status']}")
        conn.execute(
            "UPDATE shifts SET status = 'cancelled', cancel_reason = ?, updated_at = ?"
            " WHERE id = ?",
            (reason, stamp, shift_id),
        )
        store.audit(
            actor=actor,
            action="shift:cancel",
            entity="person",
            entity_id=str(row["person_slug"]),
            detail=f"shift={shift_id} reason={reason}",
            now=now,
        )
    return get_shift(store, shift_id)
