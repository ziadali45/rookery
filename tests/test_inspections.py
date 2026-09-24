"""Inspections: derived results and checklist validation."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from helpers import make_enclosure, make_person
from rookery.errors import InvalidInputError
from rookery.inspections import (
    ChecklistItem,
    Inspection,
    inspection_items,
    list_inspections,
    record_inspection,
)
from rookery.store import Store

NOW = datetime(2026, 12, 28, 9, 0, tzinfo=timezone.utc)


def _inspect(store: Store, items: tuple[ChecklistItem, ...], findings: str = "") -> Inspection:
    return record_inspection(
        store,
        actor="ada",
        code="insp-001",
        enclosure_slug="north-aviary",
        inspector_slug="ken-keeper",
        inspected_on=date(2026, 12, 28),
        items=items,
        findings=findings,
        now=NOW,
    )


def test_result_is_derived_from_items(store: Store) -> None:
    make_enclosure(store)
    make_person(store, name="Ken Keeper", email="ken@example.org", role="keeper")
    passed = _inspect(store, (ChecklistItem("mesh", "pass"), ChecklistItem("water", "na")))
    assert passed.result == "pass"


def test_failed_item_fails_inspection_and_needs_notes(store: Store) -> None:
    make_enclosure(store)
    make_person(store, name="Ken Keeper", email="ken@example.org", role="keeper")
    with pytest.raises(InvalidInputError, match="needs a note"):
        _inspect(store, (ChecklistItem("locks", "fail"),), findings="latch broken")
    failed = _inspect(
        store, (ChecklistItem("locks", "fail", "latch bent"),), findings="latch broken"
    )
    assert failed.result == "fail"


def test_empty_and_all_na_checklists_refused(store: Store) -> None:
    make_enclosure(store)
    make_person(store, name="Ken Keeper", email="ken@example.org", role="keeper")
    with pytest.raises(InvalidInputError, match="at least one"):
        _inspect(store, ())
    with pytest.raises(InvalidInputError, match="every item na"):
        _inspect(store, (ChecklistItem("mesh", "na"),))
    with pytest.raises(InvalidInputError, match="duplicate"):
        _inspect(store, (ChecklistItem("mesh", "pass"), ChecklistItem("mesh", "pass")))


def test_list_and_items(store: Store) -> None:
    make_enclosure(store)
    make_person(store, name="Ken Keeper", email="ken@example.org", role="keeper")
    _inspect(store, (ChecklistItem("mesh", "pass"), ChecklistItem("locks", "pass")))
    assert [row.code for row in list_inspections(store, result="pass")] == ["insp-001"]
    assert list_inspections(store, result="fail") == []
    assert [item.item for item in inspection_items(store, "insp-001")] == ["mesh", "locks"]
