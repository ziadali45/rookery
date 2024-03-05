"""Incident follow-up actions and closure.

An incident closes only when every follow-up action is done or
cancelled; closing over open actions would bury the lesson.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import ConflictError, InvalidInputError, NotFoundError
from rookery.incidents import Incident, get_incident
from rookery.people import ROLES, require_active_person
from rookery.records import DictRecord, row_record
from rookery.store import Store, insert_row
from rookery.validation import basis_points, require_actor, require_name, require_period, stamp_now

ACTION_STATUSES = ("open", "done", "cancelled")


@dataclass(frozen=True)
class IncidentAction(DictRecord):
    id: int
    incident_code: str
    title: str
    owner_slug: str
    due_on: str
    status: str
    completed_at: str | None
    created_at: str
    updated_at: str


_SELECT = (
    "SELECT incident_actions.*, incidents.code AS incident_code,"
    " people.slug AS owner_slug FROM incident_actions"
    " JOIN incidents ON incidents.id = incident_actions.incident_id"
    " JOIN people ON people.id = incident_actions.owner_id"
)


def add_incident_action(
    store: Store,
    *,
    actor: str,
    incident_code: str,
    title: str,
    owner_slug: str,
    due_on: date,
    now: datetime | None = None,
) -> IncidentAction:
    actor = require_actor(actor)
    title = require_name(title, field="title")
    incident = get_incident(store, incident_code)
    if incident.status != "open":
        raise ConflictError(f"incident {incident_code} is closed")
    moment = stamp_now(now)
    with store.transaction() as conn:
        owner = require_active_person(conn, owner_slug, roles=frozenset(ROLES), label="owner")
        action_id = insert_row(
            conn,
            "incident_actions",
            {
                "incident_id": incident.id,
                "title": title,
                "owner_id": int(owner["id"]),
                "due_on": due_on.isoformat(),
                "status": "open",
                "created_at": moment,
                "updated_at": moment,
            },
        )
        store.audit(
            actor=actor,
            action="action:add",
            entity="incident",
            entity_id=incident_code,
            detail=f"owner={owner_slug} due={due_on}",
            now=now,
        )
    return get_incident_action(store, action_id)


def get_incident_action(store: Store, action_id: int) -> IncidentAction:
    row = store.connection.execute(
        _SELECT + " WHERE incident_actions.id = ?", (action_id,)
    ).fetchone()
    if row is None:
        raise NotFoundError(f"no such incident action: {action_id}")
    return row_record(IncidentAction, row)


def list_incident_actions(store: Store, incident_code: str) -> list[IncidentAction]:
    get_incident(store, incident_code)
    rows = store.connection.execute(
        _SELECT + " WHERE incidents.code = ? ORDER BY incident_actions.due_on, incident_actions.id",
        (incident_code,),
    ).fetchall()
    return [row_record(IncidentAction, row) for row in rows]


def finish_incident_action(
    store: Store,
    *,
    actor: str,
    action_id: int,
    new_status: str,
    now: datetime | None = None,
) -> IncidentAction:
    actor = require_actor(actor)
    if new_status not in ("done", "cancelled"):
        raise InvalidInputError(f"action status must be done or cancelled: {new_status!r}")
    moment = stamp_now(now)
    with store.transaction() as conn:
        row = conn.execute(
            "SELECT status, incident_id FROM incident_actions WHERE id = ?", (action_id,)
        ).fetchone()
        if row is None:
            raise NotFoundError(f"no such incident action: {action_id}")
        if str(row["status"]) != "open":
            raise ConflictError(f"incident action {action_id} is already {row['status']}")
        conn.execute(
            "UPDATE incident_actions SET status = ?, completed_at = ?, updated_at = ? WHERE id = ?",
            (new_status, moment if new_status == "done" else None, moment, action_id),
        )
        store.audit(
            actor=actor,
            action=f"action:{new_status}",
            entity="incident-action",
            entity_id=str(action_id),
            now=now,
        )
    return get_incident_action(store, action_id)


def close_incident(
    store: Store,
    *,
    actor: str,
    code: str,
    closure_note: str,
    now: datetime | None = None,
) -> Incident:
    actor = require_actor(actor)
    if not closure_note.strip():
        raise InvalidInputError("closing an incident requires a closure note")
    moment = stamp_now(now)
    with store.transaction() as conn:
        row = conn.execute("SELECT id, status FROM incidents WHERE code = ?", (code,)).fetchone()
        if row is None:
            raise NotFoundError(f"no such incident: {code}")
        if str(row["status"]) != "open":
            raise ConflictError(f"incident {code} is already closed")
        open_actions = conn.execute(
            "SELECT COUNT(*) AS total FROM incident_actions"
            " WHERE incident_id = ? AND status = 'open'",
            (int(row["id"]),),
        ).fetchone()
        if int(open_actions["total"]):
            raise ConflictError(
                f"incident {code} has {open_actions['total']} open action(s); "
                "finish them before closing"
            )
        conn.execute(
            "UPDATE incidents SET status = 'closed', closed_at = ?, closure_note = ?,"
            " updated_at = ? WHERE code = ?",
            (moment, closure_note.strip(), moment, code),
        )
        store.audit(
            actor=actor,
            action="close",
            entity="incident",
            entity_id=code,
            detail=closure_note.strip(),
            now=now,
        )
    return get_incident(store, code)


@dataclass(frozen=True)
class IncidentRate(DictRecord):
    kind: str
    severity: str
    incidents: int
    share_basis_points: int | None


def incident_rates(
    store: Store, *, start: date | None = None, end: date | None = None
) -> list[IncidentRate]:
    """Incident counts by kind and severity with exact shares."""
    start_text, end_text = require_period(start, end)
    rows = store.connection.execute(
        "SELECT kind, severity, COUNT(*) AS incidents,"
        " SUM(COUNT(*)) OVER () AS total FROM incidents"
        " WHERE (? IS NULL OR date(occurred_at) >= ?)"
        " AND (? IS NULL OR date(occurred_at) <= ?)"
        " GROUP BY kind, severity ORDER BY incidents DESC, kind, severity",
        (start_text, start_text, end_text, end_text),
    ).fetchall()
    return [
        IncidentRate(
            kind=str(row["kind"]),
            severity=str(row["severity"]),
            incidents=int(row["incidents"]),
            share_basis_points=basis_points(int(row["incidents"]), int(row["total"])),
        )
        for row in rows
    ]
