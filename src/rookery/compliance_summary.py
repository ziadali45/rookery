"""Compliance summary: headline counts for the calendar queues."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.compliance_calendar import compliance_calendar
from rookery.records import DictRecord
from rookery.store import Store


@dataclass(frozen=True)
class ComplianceSummary(DictRecord):
    as_of: str
    within_days: int
    deadlines: int
    overdue: int
    due_within_7_days: int
    kinds: int


def compliance_summary(store: Store, *, as_of: date, within_days: int = 90) -> ComplianceSummary:
    rows = compliance_calendar(store, as_of=as_of, within_days=within_days)
    return ComplianceSummary(
        as_of=as_of.isoformat(),
        within_days=within_days,
        deadlines=len(rows),
        overdue=sum(1 for row in rows if row.overdue),
        due_within_7_days=sum(1 for row in rows if 0 <= row.days_remaining <= 7),
        kinds=len({row.kind for row in rows}),
    )
