"""Permit inspection recording rules."""

from __future__ import annotations

from datetime import date

import pytest

from helpers_permits import make_permit
from rookery.errors import InvalidInputError
from rookery.permit_inspections import list_inspections, record_inspection
from rookery.store import Store


def test_record_and_list(store: Store) -> None:
    permit = make_permit(store)
    inspection = record_inspection(
        store,
        actor="ada",
        permit_slug=permit.slug,
        inspected_on=date(2026, 6, 1),
        inspector="Inspector Rao",
        outcome="conditional",
        findings="Fence repair required",
        next_due_on=date(2026, 12, 1),
    )
    assert inspection.outcome == "conditional"
    assert [i.id for i in list_inspections(store, outcome="conditional")] == [inspection.id]
    assert list_inspections(store, outcome="pass") == []


def test_findings_required_unless_pass(store: Store) -> None:
    permit = make_permit(store)
    with pytest.raises(InvalidInputError, match="findings"):
        record_inspection(
            store,
            actor="ada",
            permit_slug=permit.slug,
            inspected_on=date(2026, 6, 1),
            inspector="Rao",
            outcome="fail",
        )
    with pytest.raises(InvalidInputError, match="next_due_on"):
        record_inspection(
            store,
            actor="ada",
            permit_slug=permit.slug,
            inspected_on=date(2026, 6, 1),
            inspector="Rao",
            outcome="pass",
            next_due_on=date(2026, 6, 1),
        )
