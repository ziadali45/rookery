"""Compliance calendar merges deadlines into one sorted queue."""

from __future__ import annotations

from datetime import date

from helpers import qualify_person
from helpers_permits import make_permit
from helpers_research import make_project
from rookery.compliance_calendar import compliance_calendar
from rookery.store import Store


def test_permit_deadline_and_overdue(store: Store) -> None:
    make_permit(store)
    rows = compliance_calendar(store, as_of=date(2026, 12, 1), within_days=90)
    assert [(r.kind, r.label, r.days_remaining, r.overdue) for r in rows] == [
        ("permit-expiry", "keeping-permit-2026", 31, 0)
    ]
    assert compliance_calendar(store, as_of=date(2026, 12, 1), within_days=10) == []
    overdue = compliance_calendar(store, as_of=date(2027, 2, 1), within_days=90)
    assert overdue[0].overdue == 1 and overdue[0].days_remaining == -31


def test_ethics_and_qualification_sources(store: Store) -> None:
    make_project(store)
    qualify_person(store)
    rows = compliance_calendar(store, as_of=date(2026, 12, 1), within_days=90)
    assert [(r.kind, r.label) for r in rows] == [
        ("ethics-expiry", "kite-diet-study"),
        ("qualification-expiry", "vera-vet:medication"),
    ]
