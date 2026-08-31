"""Headline counts across accessibility."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.records import DictRecord, row_record
from rookery.store import Store


@dataclass(frozen=True)
class AccessSummary(DictRecord):
    profiles: int
    large_print: int
    requests_open: int
    requests_overdue: int
    requests_fulfilled: int


def access_summary(store: Store, *, as_of: date) -> AccessSummary:
    row = store.connection.execute(
        "SELECT"
        " (SELECT COUNT(*) FROM access_profiles WHERE status = 'active') AS profiles,"
        " (SELECT COUNT(*) FROM access_profiles WHERE status = 'active'"
        "   AND preferred_format = 'large-print') AS large_print,"
        " (SELECT COUNT(*) FROM access_requests"
        "   WHERE status IN ('open', 'in-progress')) AS requests_open,"
        " (SELECT COUNT(*) FROM access_requests"
        "   WHERE status IN ('open', 'in-progress') AND due_on < ?)"
        "  AS requests_overdue,"
        " (SELECT COUNT(*) FROM access_requests WHERE status = 'fulfilled')"
        "  AS requests_fulfilled",
        (as_of.isoformat(),),
    ).fetchone()
    return row_record(AccessSummary, row)
