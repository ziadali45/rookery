"""Maintenance read models: overdue work and per-enclosure load.

Downtime pressure is derived, never stored: open and overdue counts
plus the oldest open due date show how long work has waited.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.maintenance import WORK_ORDER_SELECT, WorkOrder
from rookery.records import DictRecord, row_record
from rookery.store import Store


def overdue_work_orders(store: Store, *, on: date) -> list[WorkOrder]:
    """Open work past its due date on ``on``, oldest due first."""
    rows = store.connection.execute(
        WORK_ORDER_SELECT + " WHERE work_orders.status IN ('open', 'in-progress')"
        " AND work_orders.due_on < ?"
        " ORDER BY work_orders.due_on, work_orders.id",
        (on.isoformat(),),
    ).fetchall()
    return [row_record(WorkOrder, row) for row in rows]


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
    """Per-enclosure maintenance load and linked cost, one grouped query."""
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
