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


@dataclass(frozen=True)
class KindCountRow(DictRecord):
    kind: str
    deadlines: int
    overdue: int


def deadlines_by_kind(store: Store, *, as_of: date, within_days: int = 90) -> list[KindCountRow]:
    rows = compliance_calendar(store, as_of=as_of, within_days=within_days)
    kinds: dict[str, list[int]] = {}
    for row in rows:
        counts = kinds.setdefault(row.kind, [0, 0])
        counts[0] += 1
        counts[1] += row.overdue
    return [
        KindCountRow(kind=kind, deadlines=counts[0], overdue=counts[1])
        for kind, counts in sorted(kinds.items())
    ]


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
