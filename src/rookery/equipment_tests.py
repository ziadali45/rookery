"""Equipment tests: calibration, PAT, and inspection records.

A pass moves the matching due date; a fail takes the asset out of
service into maintenance in the same transaction, so a failed
incubator cannot quietly stay available.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from rookery.equipment import EQUIPMENT, Equipment, get_equipment
from rookery.errors import InvalidInputError, StateTransitionError
from rookery.records import DictRecord, list_records
from rookery.store import Store, create_child_row
from rookery.validation import require_actor, require_choice, stamp_now

TEST_KINDS = ("calibration", "pat", "inspection")
TEST_RESULTS = ("pass", "fail")
_DUE_COLUMNS = {
    "calibration": "calibration_due_on",
    "pat": "test_due_on",
    "inspection": "test_due_on",
}


@dataclass(frozen=True)
class EquipmentTest(DictRecord):
    id: int
    equipment_slug: str
    tested_on: str
    kind: str
    result: str
    next_due_on: str | None
    tester: str
    notes: str
    created_at: str


def record_test(
    store: Store,
    *,
    actor: str,
    equipment_slug: str,
    tested_on: date,
    kind: str,
    result: str,
    next_due_on: date | None = None,
    tester: str = "",
    notes: str = "",
    now: datetime | None = None,
) -> Equipment:
    actor = require_actor(actor)
    require_choice(kind, TEST_KINDS, field="kind")
    require_choice(result, TEST_RESULTS, field="result")
    if result == "pass" and next_due_on is None:
        raise InvalidInputError("a passing test needs next_due_on")
    if result == "fail" and next_due_on is not None:
        raise InvalidInputError("a failing test does not set next_due_on")
    if next_due_on is not None and next_due_on <= tested_on:
        raise InvalidInputError("next_due_on must be after tested_on")

    def check(conn: sqlite3.Connection) -> dict[str, object]:
        row = EQUIPMENT.require_row(conn, equipment_slug)
        if str(row["status"]) == "retired":
            raise StateTransitionError(f"equipment {equipment_slug} is retired")
        if tested_on.isoformat() < str(row["acquired_on"]):
            raise InvalidInputError("tested_on is before the asset was acquired")
        if result == "pass":
            # Column name from the closed mapping above; values bound.
            conn.execute(
                f"UPDATE equipment SET {_DUE_COLUMNS[kind]} = ?, updated_at = ?"  # noqa: S608  # nosec B608
                " WHERE id = ?",
                (next_due_on.isoformat() if next_due_on else None, stamp_now(now), int(row["id"])),
            )
        else:
            conn.execute(
                "UPDATE equipment SET status = 'maintenance', updated_at = ? WHERE id = ?",
                (stamp_now(now), int(row["id"])),
            )
        return {"equipment_id": int(row["id"])}

    create_child_row(
        store,
        "equipment_tests",
        {
            "tested_on": tested_on.isoformat(),
            "kind": kind,
            "result": result,
            "next_due_on": next_due_on.isoformat() if next_due_on else None,
            "tester": tester.strip(),
            "notes": notes.strip(),
        },
        actor=actor,
        action="equipment:test",
        entity="equipment",
        entity_id=equipment_slug,
        detail=f"{kind} {result}",
        now=now,
        check=check,
    )
    return get_equipment(store, equipment_slug)


def list_tests(store: Store, equipment_slug: str) -> list[EquipmentTest]:
    get_equipment(store, equipment_slug)
    return list_records(
        store.connection,
        EquipmentTest,
        "SELECT equipment_tests.id, equipment.slug AS equipment_slug,"
        " equipment_tests.tested_on, equipment_tests.kind, equipment_tests.result,"
        " equipment_tests.next_due_on, equipment_tests.tester, equipment_tests.notes,"
        " equipment_tests.created_at FROM equipment_tests"
        " JOIN equipment ON equipment.id = equipment_tests.equipment_id"
        " WHERE equipment.slug = ? ORDER BY equipment_tests.tested_on, equipment_tests.id",
        (equipment_slug,),
    )
