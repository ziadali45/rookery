"""COSHH reports: review queue and register gaps."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.coshh import list_substances
from rookery.records import DictRecord
from rookery.store import Store
from rookery.validation import expiry_window


@dataclass(frozen=True)
class CoshhDue(DictRecord):
    slug: str
    name: str
    hazard_class: str
    storage_location: str
    stock_item_slug: str | None
    review_due_on: str
    review_state: str


def due_substances(store: Store, *, as_of: date, within_days: int = 30) -> list[CoshhDue]:
    _start, horizon = expiry_window(as_of, within_days)
    rows = [
        CoshhDue(
            slug=item.slug,
            name=item.name,
            hazard_class=item.hazard_class,
            storage_location=item.storage_location,
            stock_item_slug=item.stock_item_slug,
            review_due_on=item.review_due_on,
            review_state=item.review_state(as_of),
        )
        for item in list_substances(store, status="in-use")
        if item.review_due_on <= horizon
    ]
    return sorted(rows, key=lambda row: (row.review_due_on, row.slug))


def coshh_summary(store: Store, *, as_of: date) -> dict[str, int]:
    items = list_substances(store)
    in_use = [item for item in items if item.status == "in-use"]
    return {
        "substances": len(items),
        "in_use": len(in_use),
        "withdrawn": len(items) - len(in_use),
        "unlinked": sum(1 for item in in_use if item.stock_item_slug is None),
        "missing_sds": sum(1 for item in in_use if not item.safety_data_sheet),
        "overdue": sum(1 for item in in_use if item.review_state(as_of) == "overdue"),
        "due_soon": sum(1 for item in in_use if item.review_state(as_of) == "due-soon"),
    }
