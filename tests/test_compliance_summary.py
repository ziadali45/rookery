"""Compliance summary counts overdue and imminent deadlines."""

from __future__ import annotations

from datetime import date

from helpers_permits import make_permit
from rookery.compliance_summary import compliance_summary, deadlines_by_kind
from rookery.obligations import create_obligation
from rookery.store import Store


def test_summary_counts(store: Store) -> None:
    make_permit(store)
    create_obligation(
        store,
        actor="ada",
        title="Annual permit return",
        owner="ada",
        due_on=date(2026, 12, 5),
    )
    summary = compliance_summary(store, as_of=date(2026, 12, 1))
    assert summary.deadlines == 2
    assert summary.overdue == 0
    assert summary.due_within_7_days == 1
    assert summary.kinds == 2
    later = compliance_summary(store, as_of=date(2027, 2, 1))
    assert later.overdue == 2
    by_kind = deadlines_by_kind(store, as_of=date(2027, 2, 1))
    assert [(r.kind, r.deadlines, r.overdue) for r in by_kind] == [
        ("obligation", 1, 1),
        ("permit-expiry", 1, 1),
    ]
