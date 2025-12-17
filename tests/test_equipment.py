from datetime import date

import pytest

from helpers import make_equipment
from rookery.equipment import (
    change_equipment_status,
    get_equipment,
    list_equipment,
    relocate_equipment,
)
from rookery.errors import InvalidInputError, StateTransitionError
from rookery.store import Store


def test_equipment_register_and_due_state(store: Store) -> None:
    item = make_equipment(store)
    assert item.slug == "incubator-one"
    assert item.next_due_on() == "2026-06-01"
    assert item.due_state(date(2026, 1, 1)) == "clear"
    assert item.due_state(date(2026, 5, 15)) == "due-soon"
    assert item.due_state(date(2026, 6, 2)) == "overdue"
    assert get_equipment(store, "incubator-one").location == "clinic"
    assert [row.slug for row in list_equipment(store, category="medical")] == ["incubator-one"]
    plain = make_equipment(
        store, name="Net", category="capture", calibration_due_on=None, test_due_on=None
    )
    assert plain.next_due_on() is None and plain.due_state(date(2030, 1, 1)) == "clear"


def test_equipment_refusals_and_transitions(store: Store) -> None:
    with pytest.raises(InvalidInputError, match="category"):
        make_equipment(store, category="vehicles")
    with pytest.raises(InvalidInputError, match="calibration_due_on"):
        make_equipment(store, calibration_due_on=date(2024, 1, 1))
    make_equipment(store)
    assert (
        change_equipment_status(
            store, actor="ada", slug="incubator-one", new_status="in-use"
        ).status
        == "in-use"
    )
    with pytest.raises(StateTransitionError):
        change_equipment_status(store, actor="ada", slug="incubator-one", new_status="retired")


def test_relocate_equipment_audits_old_location(store: Store) -> None:
    make_equipment(store)
    moved = relocate_equipment(store, actor="ada", slug="incubator-one", location="nursery")
    assert moved.location == "nursery"
    row = store.connection.execute(
        "SELECT detail FROM audit_log WHERE action = 'equipment:relocate'"
    ).fetchone()
    assert row["detail"] == "clinic -> nursery"
