"""Equipment loans: checkout, return, and derived overdue.

An asset on loan is in-use; returning it makes it available again.
Overdue is derived from the due date and the absence of a return,
never stored.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from rookery.equipment import EQUIPMENT, get_equipment
from rookery.errors import InvalidInputError, NotFoundError, StateTransitionError
from rookery.people import ROLES, require_active_person
from rookery.records import DictRecord, get_by_id, list_records
from rookery.store import Store, create_child_row
from rookery.validation import require_actor, stamp_now


@dataclass(frozen=True)
class EquipmentLoan(DictRecord):
    id: int
    equipment_slug: str
    person_slug: str
    checked_out_on: str
    due_on: str
    returned_on: str | None
    condition_out: str
    condition_in: str
    created_at: str
    updated_at: str

    def is_overdue(self, as_of: date) -> bool:
        return self.returned_on is None and self.due_on < as_of.isoformat()


_SELECT = (
    "SELECT equipment_loans.id, equipment.slug AS equipment_slug,"
    " people.slug AS person_slug, equipment_loans.checked_out_on,"
    " equipment_loans.due_on, equipment_loans.returned_on,"
    " equipment_loans.condition_out, equipment_loans.condition_in,"
    " equipment_loans.created_at, equipment_loans.updated_at"
    " FROM equipment_loans"
    " JOIN equipment ON equipment.id = equipment_loans.equipment_id"
    " JOIN people ON people.id = equipment_loans.person_id"
)


def checkout_equipment(
    store: Store,
    *,
    actor: str,
    equipment_slug: str,
    person_slug: str,
    checked_out_on: date,
    due_on: date,
    condition_out: str = "",
    now: datetime | None = None,
) -> EquipmentLoan:
    actor = require_actor(actor)
    if due_on < checked_out_on:
        raise InvalidInputError("due_on is before checked_out_on")

    def check(conn: sqlite3.Connection) -> dict[str, object]:
        row = EQUIPMENT.require_row(conn, equipment_slug)
        if str(row["status"]) != "available":
            raise StateTransitionError(
                f"equipment {equipment_slug} is {row['status']}; loans need available"
            )
        item = get_equipment(store, equipment_slug)
        if item.due_state(checked_out_on) == "overdue":
            raise StateTransitionError(
                f"equipment {equipment_slug} is overdue for calibration/test"
            )
        person = require_active_person(conn, person_slug, roles=frozenset(ROLES), label="borrower")
        conn.execute(
            "UPDATE equipment SET status = 'in-use', updated_at = ? WHERE id = ?",
            (stamp_now(now), int(row["id"])),
        )
        return {
            "equipment_id": int(row["id"]),
            "person_id": int(person["id"]),
            "updated_at": stamp_now(now),
        }

    loan_id = create_child_row(
        store,
        "equipment_loans",
        {
            "checked_out_on": checked_out_on.isoformat(),
            "due_on": due_on.isoformat(),
            "returned_on": None,
            "condition_out": condition_out.strip(),
            "condition_in": "",
        },
        actor=actor,
        action="equipment:checkout",
        entity="equipment",
        entity_id=equipment_slug,
        detail=f"to {person_slug} due {due_on}",
        now=now,
        check=check,
    )
    return get_by_id(
        store.connection,
        EquipmentLoan,
        _SELECT,
        table="equipment_loans",
        label="equipment loan",
        record_id=loan_id,
    )


def return_equipment(
    store: Store,
    *,
    actor: str,
    loan_id: int,
    returned_on: date,
    condition_in: str = "",
    damaged: bool = False,
    now: datetime | None = None,
) -> EquipmentLoan:
    actor = require_actor(actor)
    with store.transaction() as conn:
        row = conn.execute(
            "SELECT equipment_loans.*, equipment.slug AS slug FROM equipment_loans"
            " JOIN equipment ON equipment.id = equipment_loans.equipment_id"
            " WHERE equipment_loans.id = ?",
            (loan_id,),
        ).fetchone()
        if row is None:
            raise NotFoundError(f"no such equipment loan: {loan_id}")
        if row["returned_on"] is not None:
            raise StateTransitionError(f"equipment loan {loan_id} is already returned")
        if returned_on.isoformat() < str(row["checked_out_on"]):
            raise InvalidInputError("returned_on is before checked_out_on")
        conn.execute(
            "UPDATE equipment_loans SET returned_on = ?, condition_in = ?,"
            " updated_at = ? WHERE id = ?",
            (returned_on.isoformat(), condition_in.strip(), stamp_now(now), loan_id),
        )
        conn.execute(
            "UPDATE equipment SET status = ?, updated_at = ? WHERE id = ?",
            ("maintenance" if damaged else "available", stamp_now(now), int(row["equipment_id"])),
        )
        store.audit(
            actor,
            "equipment:return",
            "equipment",
            str(row["slug"]),
            "damaged" if damaged else "",
            now,
        )
    return get_by_id(
        store.connection,
        EquipmentLoan,
        _SELECT,
        table="equipment_loans",
        label="equipment loan",
        record_id=loan_id,
    )


def list_loans(
    store: Store, *, equipment_slug: str | None = None, person_slug: str | None = None
) -> list[EquipmentLoan]:
    return list_records(
        store.connection,
        EquipmentLoan,
        f"{_SELECT} WHERE (? IS NULL OR equipment.slug = ?)"
        " AND (? IS NULL OR people.slug = ?)"
        " ORDER BY equipment_loans.due_on, equipment_loans.id",
        (equipment_slug, equipment_slug, person_slug, person_slug),
    )


def overdue_loans(store: Store, *, as_of: date) -> list[EquipmentLoan]:
    return list_records(
        store.connection,
        EquipmentLoan,
        f"{_SELECT} WHERE equipment_loans.returned_on IS NULL"
        " AND equipment_loans.due_on < ?"
        " ORDER BY equipment_loans.due_on, equipment_loans.id",
        (as_of.isoformat(),),
    )
