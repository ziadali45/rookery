"""Permit portfolio and overdue inspection reporting."""

from __future__ import annotations

from datetime import date

from helpers_permits import make_permit
from rookery.permit_inspections import record_inspection
from rookery.permit_portfolio import (
    overdue_inspections,
    permit_portfolio,
    permits_by_authority,
)
from rookery.permit_status import change_permit_status
from rookery.store import Store


def test_portfolio_counts(store: Store) -> None:
    make_permit(store)
    old = make_permit(
        store,
        name="Old release",
        permit_type="release",
        issued_on=date(2024, 1, 1),
        expires_on=date(2025, 1, 1),
    )
    suspended = make_permit(store, name="Held permit")
    change_permit_status(
        store, actor="ada", slug=suspended.slug, new_status="suspended", reason="review"
    )
    rows = {row.permit_type: row for row in permit_portfolio(store, as_of=date(2026, 6, 1))}
    assert (rows["keeping"].total, rows["keeping"].valid, rows["keeping"].suspended) == (2, 1, 1)
    assert rows["release"].expired == 1
    assert old.slug == "old-release"


def test_overdue_inspections_latest_only(store: Store) -> None:
    permit = make_permit(store)
    record_inspection(
        store,
        actor="ada",
        permit_slug=permit.slug,
        inspected_on=date(2026, 1, 10),
        inspector="Rao",
        outcome="pass",
        next_due_on=date(2026, 3, 1),
    )
    record_inspection(
        store,
        actor="ada",
        permit_slug=permit.slug,
        inspected_on=date(2026, 2, 20),
        inspector="Rao",
        outcome="pass",
        next_due_on=date(2027, 2, 1),
    )
    assert overdue_inspections(store, as_of=date(2026, 6, 1)) == []
    assert len(overdue_inspections(store, as_of=date(2027, 3, 1))) == 1


def test_permits_by_authority(store: Store) -> None:
    make_permit(store)
    make_permit(store, name="Old permit", issued_on=date(2024, 1, 1), expires_on=date(2025, 1, 1))
    rows = permits_by_authority(store, as_of=date(2026, 6, 1))
    assert [(r.authority, r.permits, r.valid, r.expired) for r in rows] == [
        ("Wildlife Agency", 2, 1, 1)
    ]
