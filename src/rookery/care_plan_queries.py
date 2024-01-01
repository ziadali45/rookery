"""Reading care plans: the record shape, lookups, and dose queries.

Writes (create/transition) live in :mod:`rookery.care_plans`; this
module owns how a stored plan and its medication items are read
back, in one batched query for items rather than one per plan.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass

from rookery.errors import ConflictError, NotFoundError
from rookery.medications import DoseCalculation, MedicationItem, dose_milli_mg
from rookery.patient_refs import require_patient_id
from rookery.records import DictRecord
from rookery.store import Store, json_id_list
from rookery.validation import require_choice
from rookery.weights import weight_summary

CARE_PLAN_STATUSES = ("draft", "active", "completed", "cancelled")


@dataclass(frozen=True)
class CarePlan(DictRecord):
    id: int
    patient_code: str
    created_by_slug: str
    status: str
    feeding_instructions: str
    starts_on: str
    ends_on: str
    medications: tuple[MedicationItem, ...]
    created_at: str
    updated_at: str


def _plan_from_rows(plan_row: sqlite3.Row, item_rows: Sequence[sqlite3.Row]) -> CarePlan:
    return CarePlan(
        id=int(plan_row["id"]),
        patient_code=str(plan_row["patient_code"]),
        created_by_slug=str(plan_row["created_by_slug"]),
        status=str(plan_row["status"]),
        feeding_instructions=str(plan_row["feeding_instructions"]),
        starts_on=str(plan_row["starts_on"]),
        ends_on=str(plan_row["ends_on"]),
        medications=tuple(
            MedicationItem(
                id=int(row["id"]),
                name=str(row["name"]),
                dose_milli_mg_per_kg=int(row["dose_milli_mg_per_kg"]),
                frequency_hours=int(row["frequency_hours"]),
                route=str(row["route"]),
            )
            for row in item_rows
        ),
        created_at=str(plan_row["created_at"]),
        updated_at=str(plan_row["updated_at"]),
    )


_PLAN_SELECT = (
    "SELECT care_plans.*, patients.code AS patient_code,"
    " people.slug AS created_by_slug FROM care_plans"
    " JOIN patients ON patients.id = care_plans.patient_id"
    " JOIN people ON people.id = care_plans.created_by_id"
)


def get_care_plan(store: Store, plan_id: int) -> CarePlan:
    row = store.connection.execute(f"{_PLAN_SELECT} WHERE care_plans.id = ?", (plan_id,)).fetchone()
    if row is None:
        raise NotFoundError(f"no such care plan: {plan_id}")
    items = store.connection.execute(
        "SELECT * FROM medication_items WHERE care_plan_id = ? ORDER BY id",
        (plan_id,),
    ).fetchall()
    return _plan_from_rows(row, items)


def list_care_plans(
    store: Store, patient_code: str, *, status: str | None = None
) -> list[CarePlan]:
    if status is not None:
        require_choice(status, CARE_PLAN_STATUSES, field="status")
    require_patient_id(store, patient_code)
    rows = store.connection.execute(
        f"{_PLAN_SELECT} WHERE patients.code = ?"
        " AND (? IS NULL OR care_plans.status = ?)"
        " ORDER BY care_plans.starts_on, care_plans.id",
        (patient_code, status, status),
    ).fetchall()
    if not rows:
        return []
    # One batched query for every plan's items, grouped in Python.
    item_rows = store.connection.execute(
        "SELECT * FROM medication_items"
        " WHERE care_plan_id IN (SELECT value FROM json_each(?))"
        " ORDER BY care_plan_id, id",
        (json_id_list([int(row["id"]) for row in rows]),),
    ).fetchall()
    items_by_plan: dict[int, list[sqlite3.Row]] = {}
    for item_row in item_rows:
        items_by_plan.setdefault(int(item_row["care_plan_id"]), []).append(item_row)
    return [_plan_from_rows(row, items_by_plan.get(int(row["id"]), [])) for row in rows]


def active_care_plan(store: Store, patient_code: str) -> CarePlan | None:
    plans = list_care_plans(store, patient_code, status="active")
    return plans[0] if plans else None


def plan_doses(store: Store, plan_id: int) -> list[DoseCalculation]:
    """Dose per medication item from the patient's current weight."""
    plan = get_care_plan(store, plan_id)
    if not plan.medications:
        return []
    summary = weight_summary(store, plan.patient_code)
    if summary.current_weight_g is None:
        raise ConflictError(
            f"current weight of patient {plan.patient_code} is unknown;"
            " weigh the patient before dosing"
        )
    weight_g = summary.current_weight_g
    return [
        DoseCalculation(
            medication_name=item.name,
            weight_g=weight_g,
            dose_milli_mg_per_kg=item.dose_milli_mg_per_kg,
            dose_milli_mg=dose_milli_mg(item.dose_milli_mg_per_kg, weight_g),
            frequency_hours=item.frequency_hours,
            route=item.route,
        )
        for item in plan.medications
    ]
