"""Packs past due and still unpublished."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.records import DictRecord, list_records
from rookery.store import Store


@dataclass(frozen=True)
class OverduePack(DictRecord):
    slug: str
    name: str
    kind: str
    due_on: str
    status: str
    days_overdue: int


def overdue_packs(store: Store, *, as_of: date) -> list[OverduePack]:
    day = as_of.isoformat()
    return list_records(
        store.connection,
        OverduePack,
        "SELECT slug, name, kind, due_on, status,"
        " CAST(julianday(?) - julianday(due_on) AS INTEGER) AS days_overdue"
        " FROM report_packs"
        " WHERE status NOT IN ('published', 'withdrawn') AND due_on < ?"
        " ORDER BY due_on, slug",
        (day, day),
    )
