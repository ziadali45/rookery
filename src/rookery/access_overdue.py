"""Open access requests past their due date."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.records import DictRecord, list_records
from rookery.store import Store


@dataclass(frozen=True)
class OverdueAccessRequest(DictRecord):
    id: int
    profile_slug: str
    preferred_format: str
    document: str
    due_on: str
    days_overdue: int


def overdue_requests(store: Store, *, as_of: date) -> list[OverdueAccessRequest]:
    return list_records(
        store.connection,
        OverdueAccessRequest,
        "SELECT r.id, p.slug AS profile_slug, p.preferred_format,"
        " r.document, r.due_on,"
        " CAST(julianday(?) - julianday(r.due_on) AS INTEGER) AS days_overdue"
        " FROM access_requests r JOIN access_profiles p ON p.id = r.profile_id"
        " WHERE r.status IN ('open', 'in-progress') AND r.due_on < ?"
        " ORDER BY r.due_on, r.id",
        (as_of.isoformat(), as_of.isoformat()),
    )
