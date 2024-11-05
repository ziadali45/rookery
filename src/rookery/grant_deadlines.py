"""Grant reporting deadlines: dated obligations to the funder.

A deadline belongs to one grant and is submitted once; overdue is
derived from the due date, never stored, so it cannot go stale.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from rookery.errors import ConflictError, NotFoundError
from rookery.records import DictRecord, fetch_record, list_records
from rookery.store import Store, insert_row
from rookery.validation import (
    require_actor,
    require_name,
    require_non_negative_int,
    stamp_now,
)


@dataclass(frozen=True)
class GrantDeadline(DictRecord):
    id: int
    grant_slug: str
    label: str
    due_on: str
    submitted_on: str | None
    note: str
    created_at: str


_SELECT = (
    "SELECT grant_deadlines.*, grants.slug AS grant_slug FROM grant_deadlines"
    " JOIN grants ON grants.id = grant_deadlines.grant_id"
)


def _get(store: Store, deadline_id: int) -> GrantDeadline:
    return fetch_record(
        store.connection,
        GrantDeadline,
        f"{_SELECT} WHERE grant_deadlines.id = ?",
        (deadline_id,),
        label="grant deadline",
        key=deadline_id,
    )


def add_deadline(
    store: Store,
    *,
    actor: str,
    grant_slug: str,
    label: str,
    due_on: date,
    note: str = "",
    now: datetime | None = None,
) -> GrantDeadline:
    actor = require_actor(actor)
    label = require_name(label, field="label")
    with store.transaction() as conn:
        grant = conn.execute(
            "SELECT id, status FROM grants WHERE slug = ?", (grant_slug,)
        ).fetchone()
        if grant is None:
            raise NotFoundError(f"no such grant: {grant_slug}")
        if str(grant["status"]) in ("declined", "closed"):
            raise ConflictError(f"grant {grant_slug} is {grant['status']}; no new deadlines")
        clash = conn.execute(
            "SELECT id FROM grant_deadlines WHERE grant_id = ? AND label = ?",
            (int(grant["id"]), label),
        ).fetchone()
        if clash is not None:
            raise ConflictError(f"deadline already exists: {grant_slug} {label}")
        deadline_id = insert_row(
            conn,
            "grant_deadlines",
            {
                "grant_id": int(grant["id"]),
                "label": label,
                "due_on": due_on.isoformat(),
                "note": note.strip(),
                "created_at": stamp_now(now),
            },
        )
        store.audit(actor, "deadline", "grant", grant_slug, f"{label} due {due_on}", now)
    return _get(store, deadline_id)


def list_deadlines(store: Store, *, grant_slug: str | None = None) -> list[GrantDeadline]:
    if grant_slug is not None:
        row = store.connection.execute(
            "SELECT id FROM grants WHERE slug = ?", (grant_slug,)
        ).fetchone()
        if row is None:
            raise NotFoundError(f"no such grant: {grant_slug}")
    return list_records(
        store.connection,
        GrantDeadline,
        f"{_SELECT} WHERE (? IS NULL OR grants.slug = ?)"
        " ORDER BY grant_deadlines.due_on, grant_deadlines.id",
        (grant_slug, grant_slug),
    )


def submit_deadline(
    store: Store,
    *,
    actor: str,
    grant_slug: str,
    label: str,
    submitted_on: date,
    now: datetime | None = None,
) -> GrantDeadline:
    actor = require_actor(actor)
    with store.transaction() as conn:
        row = conn.execute(
            "SELECT grant_deadlines.id, grant_deadlines.submitted_on"
            " FROM grant_deadlines JOIN grants ON grants.id = grant_deadlines.grant_id"
            " WHERE grants.slug = ? AND grant_deadlines.label = ?",
            (grant_slug, label),
        ).fetchone()
        if row is None:
            raise NotFoundError(f"no such grant deadline: {grant_slug} {label}")
        if row["submitted_on"] is not None:
            raise ConflictError(f"deadline already submitted: {grant_slug} {label}")
        conn.execute(
            "UPDATE grant_deadlines SET submitted_on = ? WHERE id = ?",
            (submitted_on.isoformat(), int(row["id"])),
        )
        store.audit(actor, "deadline-submit", "grant", grant_slug, label, now)
        deadline_id = int(row["id"])
    return _get(store, deadline_id)


@dataclass(frozen=True)
class OverdueDeadline(DictRecord):
    grant_slug: str
    label: str
    due_on: str
    days_overdue: int


def overdue_deadlines(store: Store, *, as_of: date) -> list[OverdueDeadline]:
    return list_records(
        store.connection,
        OverdueDeadline,
        "SELECT grants.slug AS grant_slug, grant_deadlines.label,"
        " grant_deadlines.due_on,"
        " CAST(julianday(?) - julianday(grant_deadlines.due_on) AS INTEGER)"
        " AS days_overdue FROM grant_deadlines"
        " JOIN grants ON grants.id = grant_deadlines.grant_id"
        " WHERE grant_deadlines.submitted_on IS NULL"
        " AND grant_deadlines.due_on < ?"
        " AND grants.status IN ('applied', 'awarded')"
        " ORDER BY grant_deadlines.due_on, grant_deadlines.id",
        (as_of.isoformat(), as_of.isoformat()),
    )


@dataclass(frozen=True)
class DueSoonDeadline(DictRecord):
    grant_slug: str
    label: str
    due_on: str
    days_left: int


def due_soon_deadlines(
    store: Store, *, as_of: date, within_days: int = 30
) -> list[DueSoonDeadline]:
    """Unsubmitted deadlines due today or within the window."""
    require_non_negative_int(within_days, field="within_days")
    horizon = (as_of + timedelta(days=within_days)).isoformat()
    return list_records(
        store.connection,
        DueSoonDeadline,
        "SELECT grants.slug AS grant_slug, grant_deadlines.label,"
        " grant_deadlines.due_on,"
        " CAST(julianday(grant_deadlines.due_on) - julianday(?) AS INTEGER)"
        " AS days_left FROM grant_deadlines"
        " JOIN grants ON grants.id = grant_deadlines.grant_id"
        " WHERE grant_deadlines.submitted_on IS NULL"
        " AND grant_deadlines.due_on BETWEEN ? AND ?"
        " AND grants.status IN ('applied', 'awarded')"
        " ORDER BY grant_deadlines.due_on, grant_deadlines.id",
        (as_of.isoformat(), as_of.isoformat(), horizon),
    )
