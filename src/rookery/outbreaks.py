"""Outbreaks: declared when confirmed cases cross the threshold.

The threshold and window are the condition's declared protocol, not
a judgement call in the moment: declaration recounts confirmed
diagnoses inside the window in the same transaction and refuses
below threshold, so an outbreak record always means the rule fired.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from rookery.conditions import require_condition
from rookery.errors import ConflictError
from rookery.people import require_active_person
from rookery.records import DictRecord, fetch_record, list_records
from rookery.store import Store, insert_row
from rookery.validation import (
    current_moment,
    require_actor,
    require_not_future_date,
    require_range,
    stamp_now,
)


@dataclass(frozen=True)
class OutbreakCheck(DictRecord):
    condition_slug: str
    as_of: str
    window_days: int
    confirmed_cases: int
    threshold: int
    threshold_met: bool


def check_outbreak(
    store: Store, condition_slug: str, *, as_of: date, window_days: int = 30
) -> OutbreakCheck:
    """Confirmed cases in the window ending ``as_of``, vs threshold."""
    require_range(window_days, field="window_days", low=1, high=365)
    condition = require_condition(store.connection, condition_slug)
    window_start = (as_of - timedelta(days=window_days - 1)).isoformat()
    row = store.connection.execute(
        "SELECT COUNT(*) AS total FROM diagnoses"
        " WHERE condition_id = ? AND status = 'confirmed'"
        " AND diagnosed_on BETWEEN ? AND ?",
        (int(condition["id"]), window_start, as_of.isoformat()),
    ).fetchone()
    cases = int(row["total"])
    threshold = int(condition["outbreak_threshold"])
    return OutbreakCheck(
        condition_slug=condition_slug,
        as_of=as_of.isoformat(),
        window_days=window_days,
        confirmed_cases=cases,
        threshold=threshold,
        threshold_met=cases >= threshold,
    )


_SELECT = (
    "SELECT outbreaks.id, conditions.slug AS condition_slug,"
    " outbreaks.declared_on, people.slug AS declared_by_slug,"
    " outbreaks.window_days, outbreaks.case_count, outbreaks.status,"
    " outbreaks.closed_on, outbreaks.closure_note,"
    " outbreaks.created_at, outbreaks.updated_at"
    " FROM outbreaks"
    " JOIN conditions ON conditions.id = outbreaks.condition_id"
    " JOIN people ON people.id = outbreaks.declared_by_id"
)


@dataclass(frozen=True)
class Outbreak(DictRecord):
    id: int
    condition_slug: str
    declared_on: str
    declared_by_slug: str
    window_days: int
    case_count: int
    status: str
    closed_on: str | None
    closure_note: str
    created_at: str
    updated_at: str


def get_outbreak(store: Store, outbreak_id: int) -> Outbreak:
    return fetch_record(
        store.connection,
        Outbreak,
        f"{_SELECT} WHERE outbreaks.id = ?",
        (outbreak_id,),
        label="outbreak",
        key=outbreak_id,
    )


def declare_outbreak(
    store: Store,
    *,
    actor: str,
    condition_slug: str,
    declared_on: date,
    declared_by_slug: str,
    window_days: int = 30,
    now: datetime | None = None,
) -> Outbreak:
    actor = require_actor(actor)
    require_not_future_date(declared_on, current_moment(now), field="declared_on")
    stamp = stamp_now(now)
    with store.transaction() as conn:
        condition = require_condition(conn, condition_slug)
        vet = require_active_person(
            conn,
            declared_by_slug,
            roles=frozenset({"vet", "coordinator"}),
            label="declaring officer",
        )
        check = check_outbreak(store, condition_slug, as_of=declared_on, window_days=window_days)
        if not check.threshold_met:
            raise ConflictError(
                f"{condition_slug} has {check.confirmed_cases} confirmed case(s)"
                f" in {window_days} days; threshold is {check.threshold}"
            )
        active = conn.execute(
            "SELECT id FROM outbreaks WHERE condition_id = ? AND status = 'active'",
            (int(condition["id"]),),
        ).fetchone()
        if active is not None:
            raise ConflictError(f"outbreak already active for {condition_slug}")
        outbreak_id = insert_row(
            conn,
            "outbreaks",
            {
                "condition_id": int(condition["id"]),
                "declared_on": declared_on.isoformat(),
                "declared_by_id": int(vet["id"]),
                "window_days": window_days,
                "case_count": check.confirmed_cases,
                "status": "active",
                "closed_on": None,
                "closure_note": "",
                "created_at": stamp,
                "updated_at": stamp,
            },
        )
        store.audit(
            actor,
            "outbreak:declare",
            "condition",
            condition_slug,
            f"cases={check.confirmed_cases}",
            now,
        )
    return get_outbreak(store, outbreak_id)


def close_outbreak(
    store: Store,
    *,
    actor: str,
    outbreak_id: int,
    closed_on: date,
    closure_note: str = "",
    now: datetime | None = None,
) -> Outbreak:
    """Close only when no confirmed case of the condition stays open."""
    actor = require_actor(actor)
    require_not_future_date(closed_on, current_moment(now), field="closed_on")
    with store.transaction() as conn:
        row = conn.execute(
            "SELECT outbreaks.status, outbreaks.declared_on, outbreaks.condition_id,"
            " conditions.slug AS condition_slug FROM outbreaks"
            " JOIN conditions ON conditions.id = outbreaks.condition_id"
            " WHERE outbreaks.id = ?",
            (outbreak_id,),
        ).fetchone()
        if row is None:
            raise ConflictError(f"no such outbreak: {outbreak_id}")
        if str(row["status"]) != "active":
            raise ConflictError(f"outbreak {outbreak_id} is already closed")
        if closed_on.isoformat() < str(row["declared_on"]):
            raise ConflictError(f"closed_on {closed_on} is before declaration")
        open_cases = conn.execute(
            "SELECT COUNT(*) AS total FROM diagnoses"
            " WHERE condition_id = ? AND status = 'confirmed'",
            (int(row["condition_id"]),),
        ).fetchone()
        if int(open_cases["total"]):
            raise ConflictError(
                f"{open_cases['total']} confirmed case(s) still open; outbreak cannot close"
            )
        conn.execute(
            "UPDATE outbreaks SET status = 'closed', closed_on = ?,"
            " closure_note = ?, updated_at = ? WHERE id = ?",
            (closed_on.isoformat(), closure_note.strip(), stamp_now(now), outbreak_id),
        )
        store.audit(actor, "outbreak:close", "condition", str(row["condition_slug"]), "", now)
    return get_outbreak(store, outbreak_id)


def list_outbreaks(store: Store, *, status: str | None = None) -> list[Outbreak]:
    return list_records(
        store.connection,
        Outbreak,
        f"{_SELECT} WHERE (? IS NULL OR outbreaks.status = ?)"
        " ORDER BY outbreaks.declared_on, outbreaks.id",
        (status, status),
    )
