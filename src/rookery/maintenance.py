"""Enclosure maintenance: work orders, inspections, and cleaning.

A work order is a tracked job against one enclosure, not a note: it
has a priority, a due date, an optional active assignee, and an
explicit lifecycle. Critical open work blocks an enclosure returning
to ``available`` (enforced in :mod:`rookery.enclosures` via
:func:`open_critical_work`), so a known hazard cannot be housed over.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import ConflictError, NotFoundError
from rookery.people import ROLES, require_active_person
from rookery.records import DictRecord, row_record
from rookery.store import Store, insert_row
from rookery.transitions import require_transition
from rookery.validation import (
    require_actor,
    require_choice,
    require_name,
    require_optional_choice,
    require_slug,
    stamp_now,
)

WORK_ORDER_PRIORITIES = ("low", "normal", "high", "critical")
WORK_ORDER_STATUSES = ("open", "in-progress", "done", "cancelled")
OPEN_WORK_STATUSES = ("open", "in-progress")

_ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    "open": frozenset({"in-progress", "done", "cancelled"}),
    "in-progress": frozenset({"done", "cancelled", "open"}),
    "done": frozenset(),
    "cancelled": frozenset(),
}

_SELECT = (
    "SELECT work_orders.*, enclosures.slug AS enclosure_slug,"
    " people.slug AS assignee_slug FROM work_orders"
    " JOIN enclosures ON enclosures.id = work_orders.enclosure_id"
    " LEFT JOIN people ON people.id = work_orders.assignee_id"
)


@dataclass(frozen=True)
class WorkOrder(DictRecord):
    id: int
    code: str
    enclosure_slug: str
    title: str
    description: str
    priority: str
    status: str
    assignee_slug: str | None
    due_on: str
    cost_id: int | None
    completed_at: str | None
    cancel_reason: str
    created_at: str
    updated_at: str


def enclosure_id(conn: sqlite3.Connection, slug: str) -> int:
    """Enclosure row id inside a write transaction, or not-found."""
    row = conn.execute("SELECT id FROM enclosures WHERE slug = ?", (slug,)).fetchone()
    if row is None:
        raise NotFoundError(f"no such enclosure: {slug}")
    return int(row["id"])


def create_work_order(
    store: Store,
    *,
    actor: str,
    code: str,
    enclosure_slug: str,
    title: str,
    due_on: date,
    priority: str = "normal",
    description: str = "",
    assignee_slug: str | None = None,
    now: datetime | None = None,
) -> WorkOrder:
    actor = require_actor(actor)
    code = require_slug(code, field="code")
    title = require_name(title, field="title")
    require_choice(priority, WORK_ORDER_PRIORITIES, field="priority")
    moment = stamp_now(now)
    with store.transaction() as conn:
        found_enclosure_id = enclosure_id(conn, enclosure_slug)
        assignee_id = None
        if assignee_slug is not None:
            person = require_active_person(
                conn, assignee_slug, roles=frozenset(ROLES), label="assignee"
            )
            assignee_id = int(person["id"])
        clash = conn.execute("SELECT id FROM work_orders WHERE code = ?", (code,)).fetchone()
        if clash is not None:
            raise ConflictError(f"work order already exists: {code}")
        insert_row(
            conn,
            "work_orders",
            {
                "code": code,
                "enclosure_id": found_enclosure_id,
                "title": title,
                "description": description.strip(),
                "priority": priority,
                "status": "open",
                "assignee_id": assignee_id,
                "due_on": due_on.isoformat(),
                "created_at": moment,
                "updated_at": moment,
            },
        )
        store.audit(
            actor=actor,
            action="create",
            entity="work-order",
            entity_id=code,
            detail=f"{enclosure_slug} priority={priority} due={due_on}",
            now=now,
        )
    return get_work_order(store, code)


def get_work_order(store: Store, code: str) -> WorkOrder:
    row = store.connection.execute(_SELECT + " WHERE work_orders.code = ?", (code,)).fetchone()
    if row is None:
        raise NotFoundError(f"no such work order: {code}")
    return row_record(WorkOrder, row)


def list_work_orders(
    store: Store,
    *,
    enclosure_slug: str | None = None,
    status: str | None = None,
    priority: str | None = None,
    assignee_slug: str | None = None,
) -> list[WorkOrder]:
    """Work orders, most urgent first: priority rank, then due date."""
    require_optional_choice(status, WORK_ORDER_STATUSES, field="status")
    require_optional_choice(priority, WORK_ORDER_PRIORITIES, field="priority")
    rows = store.connection.execute(
        _SELECT + " WHERE (? IS NULL OR enclosures.slug = ?)"
        " AND (? IS NULL OR work_orders.status = ?)"
        " AND (? IS NULL OR work_orders.priority = ?)"
        " AND (? IS NULL OR people.slug = ?)"
        " ORDER BY CASE work_orders.priority WHEN 'critical' THEN 0"
        " WHEN 'high' THEN 1 WHEN 'normal' THEN 2 ELSE 3 END,"
        " work_orders.due_on, work_orders.id",
        (
            enclosure_slug,
            enclosure_slug,
            status,
            status,
            priority,
            priority,
            assignee_slug,
            assignee_slug,
        ),
    ).fetchall()
    return [row_record(WorkOrder, row) for row in rows]


def transition_work_order(
    store: Store,
    *,
    actor: str,
    code: str,
    new_status: str,
    reason: str = "",
    now: datetime | None = None,
) -> WorkOrder:
    """Move a work order; cancelling needs a reason, done stamps time."""
    actor = require_actor(actor)
    require_choice(new_status, WORK_ORDER_STATUSES, field="status")
    if new_status == "cancelled" and not reason.strip():
        raise ConflictError("cancelling a work order requires a reason")
    moment = stamp_now(now)
    with store.transaction() as conn:
        row = conn.execute("SELECT status FROM work_orders WHERE code = ?", (code,)).fetchone()
        if row is None:
            raise NotFoundError(f"no such work order: {code}")
        current = str(row["status"])
        require_transition(
            label="work order",
            key=code,
            current=current,
            new_status=new_status,
            allowed=_ALLOWED_TRANSITIONS,
        )
        conn.execute(
            "UPDATE work_orders SET status = ?,"
            " completed_at = CASE WHEN ? = 'done' THEN ? ELSE completed_at END,"
            " cancel_reason = CASE WHEN ? = 'cancelled' THEN ? ELSE cancel_reason END,"
            " updated_at = ? WHERE code = ?",
            (new_status, new_status, moment, new_status, reason.strip(), moment, code),
        )
        store.audit(
            actor=actor,
            action=f"status:{new_status}",
            entity="work-order",
            entity_id=code,
            detail=f"{current} -> {new_status}",
            now=now,
        )
    return get_work_order(store, code)


def assign_work_order(
    store: Store, *, actor: str, code: str, assignee_slug: str, now: datetime | None = None
) -> WorkOrder:
    """Assign open work to an active person; closed work stays closed."""
    actor = require_actor(actor)
    moment = stamp_now(now)
    with store.transaction() as conn:
        row = conn.execute("SELECT status FROM work_orders WHERE code = ?", (code,)).fetchone()
        if row is None:
            raise NotFoundError(f"no such work order: {code}")
        if str(row["status"]) not in OPEN_WORK_STATUSES:
            raise ConflictError(f"work order {code} is {row['status']} and cannot be assigned")
        person = require_active_person(
            conn, assignee_slug, roles=frozenset(ROLES), label="assignee"
        )
        conn.execute(
            "UPDATE work_orders SET assignee_id = ?, updated_at = ? WHERE code = ?",
            (int(person["id"]), moment, code),
        )
        store.audit(
            actor=actor,
            action="assign",
            entity="work-order",
            entity_id=code,
            detail=f"assignee={assignee_slug}",
            now=now,
        )
    return get_work_order(store, code)


def link_work_order_cost(
    store: Store, *, actor: str, code: str, cost_id: int, now: datetime | None = None
) -> WorkOrder:
    """Link the recorded cost of the job; one cost, never silently swapped."""
    actor = require_actor(actor)
    moment = stamp_now(now)
    with store.transaction() as conn:
        row = conn.execute("SELECT cost_id FROM work_orders WHERE code = ?", (code,)).fetchone()
        if row is None:
            raise NotFoundError(f"no such work order: {code}")
        if row["cost_id"] is not None:
            raise ConflictError(f"work order {code} already links cost {row['cost_id']}")
        cost = conn.execute("SELECT id FROM costs WHERE id = ?", (cost_id,)).fetchone()
        if cost is None:
            raise NotFoundError(f"no such cost: {cost_id}")
        conn.execute(
            "UPDATE work_orders SET cost_id = ?, updated_at = ? WHERE code = ?",
            (cost_id, moment, code),
        )
        store.audit(
            actor=actor,
            action="link-cost",
            entity="work-order",
            entity_id=code,
            detail=f"cost={cost_id}",
            now=now,
        )
    return get_work_order(store, code)


def overdue_work_orders(store: Store, *, on: date) -> list[WorkOrder]:
    """Open work past its due date on ``on``, oldest due first."""
    rows = store.connection.execute(
        _SELECT + " WHERE work_orders.status IN ('open', 'in-progress')"
        " AND work_orders.due_on < ?"
        " ORDER BY work_orders.due_on, work_orders.id",
        (on.isoformat(),),
    ).fetchall()
    return [row_record(WorkOrder, row) for row in rows]


def open_critical_work(conn: sqlite3.Connection, enclosure_id: int) -> int:
    """Open critical orders against an enclosure, read inside the lock."""
    row = conn.execute(
        "SELECT COUNT(*) AS total FROM work_orders"
        " WHERE enclosure_id = ? AND priority = 'critical'"
        " AND status IN ('open', 'in-progress')",
        (enclosure_id,),
    ).fetchone()
    return int(row["total"])


@dataclass(frozen=True)
class EnclosureMaintenance(DictRecord):
    enclosure_slug: str
    open_orders: int
    open_critical: int
    overdue_orders: int
    completed_orders: int
    linked_cost_cents: int
    oldest_open_due_on: str | None


def maintenance_summary(store: Store, *, on: date) -> list[EnclosureMaintenance]:
    """Per-enclosure maintenance load and linked cost, one grouped query.

    Downtime pressure is derived, never stored: open and overdue counts
    plus the oldest open due date show how long work has waited.
    """
    rows = store.connection.execute(
        "SELECT enclosures.slug AS enclosure_slug,"
        " SUM(CASE WHEN work_orders.status IN ('open', 'in-progress') THEN 1 ELSE 0 END)"
        " AS open_orders,"
        " SUM(CASE WHEN work_orders.status IN ('open', 'in-progress')"
        " AND work_orders.priority = 'critical' THEN 1 ELSE 0 END) AS open_critical,"
        " SUM(CASE WHEN work_orders.status IN ('open', 'in-progress')"
        " AND work_orders.due_on < ? THEN 1 ELSE 0 END) AS overdue_orders,"
        " SUM(CASE WHEN work_orders.status = 'done' THEN 1 ELSE 0 END) AS completed_orders,"
        " COALESCE(SUM(costs.amount_cents), 0) AS linked_cost_cents,"
        " MIN(CASE WHEN work_orders.status IN ('open', 'in-progress')"
        " THEN work_orders.due_on END) AS oldest_open_due_on"
        " FROM enclosures"
        " JOIN work_orders ON work_orders.enclosure_id = enclosures.id"
        " LEFT JOIN costs ON costs.id = work_orders.cost_id"
        " GROUP BY enclosures.slug ORDER BY enclosures.slug",
        (on.isoformat(),),
    ).fetchall()
    return [row_record(EnclosureMaintenance, row) for row in rows]
