"""Equipment reports: due queues and register summaries."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.equipment import list_equipment
from rookery.equipment_loans import overdue_loans
from rookery.records import DictRecord, list_records
from rookery.store import Store
from rookery.validation import expiry_window


@dataclass(frozen=True)
class EquipmentDue(DictRecord):
    slug: str
    name: str
    category: str
    status: str
    next_due_on: str
    due_state: str


def due_equipment(store: Store, *, as_of: date, within_days: int = 30) -> list[EquipmentDue]:
    """Non-retired assets overdue or due inside the window."""
    _start, horizon = expiry_window(as_of, within_days)
    rows: list[EquipmentDue] = []
    for item in list_equipment(store):
        due = item.next_due_on()
        if item.status == "retired" or due is None or due > horizon:
            continue
        rows.append(
            EquipmentDue(
                slug=item.slug,
                name=item.name,
                category=item.category,
                status=item.status,
                next_due_on=due,
                due_state=item.due_state(as_of),
            )
        )
    return sorted(rows, key=lambda row: (row.next_due_on, row.slug))


@dataclass(frozen=True)
class EquipmentSummary(DictRecord):
    category: str
    assets: int
    available: int
    in_use: int
    maintenance: int
    replacement_cents: int


def equipment_summary(store: Store) -> list[EquipmentSummary]:
    """Counts and replacement value per category, grouped in SQL."""
    return list_records(
        store.connection,
        EquipmentSummary,
        "SELECT category, COUNT(*) AS assets,"
        " SUM(status = 'available') AS available,"
        " SUM(status = 'in-use') AS in_use,"
        " SUM(status = 'maintenance') AS maintenance,"
        " SUM(replacement_cents) AS replacement_cents"
        " FROM equipment WHERE status != 'retired'"
        " GROUP BY category ORDER BY category",
    )


def register_totals(store: Store, *, as_of: date) -> dict[str, int]:
    items = list_equipment(store)
    return {
        "assets": len(items),
        "available": sum(1 for item in items if item.status == "available"),
        "in_use": sum(1 for item in items if item.status == "in-use"),
        "maintenance": sum(1 for item in items if item.status == "maintenance"),
        "retired": sum(1 for item in items if item.status == "retired"),
        "overdue": sum(
            1 for item in items if item.status != "retired" and item.due_state(as_of) == "overdue"
        ),
        "overdue_loans": len(overdue_loans(store, as_of=as_of)),
        "replacement_cents": sum(
            item.replacement_cents for item in items if item.status != "retired"
        ),
    }
