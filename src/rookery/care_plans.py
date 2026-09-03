"""Care plans: feeding and medication instructions for one patient.

A plan starts as a draft. Activating it explicitly completes any plan
that was active for the same patient, inside the same transaction, so
there is never a moment with two active plans or an unexplained gap.
Medication dose rates are stored as milli-milligrams per kilogram and
doses are computed from the patient's current derived weight with
integer arithmetic, rounded half-up to the nearest milli-milligram.
An unknown current weight refuses the calculation instead of dosing
from zero.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from datetime import date, datetime, timezone

from rookery.errors import (
    ConflictError,
    InvalidInputError,
    NotFoundError,
    PermissionRuleError,
    StateTransitionError,
)
from rookery.medications import (
    DoseCalculation,
    MedicationInstruction,
    MedicationItem,
    dose_milli_mg,
    validate_medications,
)
from rookery.patients import TERMINAL_STATUSES
from rookery.store import Store, json_id_list
from rookery.validation import format_timestamp, require_actor, require_choice
from rookery.weights import weight_summary

CARE_PLAN_STATUSES = ("draft", "active", "completed", "cancelled")
PLAN_AUTHOR_ROLES = frozenset({"vet", "vet-nurse"})

_ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    "draft": frozenset({"active", "cancelled"}),
    "active": frozenset({"completed", "cancelled"}),
    "completed": frozenset(),
    "cancelled": frozenset(),
}


@dataclass(frozen=True)
class CarePlan:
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

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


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
    exists = store.connection.execute(
        "SELECT id FROM patients WHERE code = ?", (patient_code,)
    ).fetchone()
    if exists is None:
        raise NotFoundError(f"no such patient: {patient_code}")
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


def create_care_plan(
    store: Store,
    *,
    actor: str,
    patient_code: str,
    created_by_slug: str,
    starts_on: date,
    ends_on: date,
    feeding_instructions: str = "",
    medications: Sequence[MedicationInstruction] = (),
    now: datetime | None = None,
) -> CarePlan:
    actor = require_actor(actor)
    if ends_on < starts_on:
        raise InvalidInputError(f"ends_on {ends_on} is before starts_on {starts_on}")
    validated = validate_medications(medications)
    stamp = format_timestamp(now if now is not None else datetime.now(timezone.utc))
    with store.transaction() as conn:
        patient = conn.execute(
            "SELECT id, status FROM patients WHERE code = ?", (patient_code,)
        ).fetchone()
        if patient is None:
            raise NotFoundError(f"no such patient: {patient_code}")
        if str(patient["status"]) in TERMINAL_STATUSES:
            raise StateTransitionError(
                f"patient {patient_code} is {patient['status']}; the record is closed"
            )
        author = conn.execute(
            "SELECT id, role, status FROM people WHERE slug = ?", (created_by_slug,)
        ).fetchone()
        if author is None:
            raise NotFoundError(f"no such person: {created_by_slug}")
        qualified = conn.execute(
            "SELECT COUNT(*) AS total FROM qualifications"
            " WHERE person_id = ? AND kind = 'medication'"
            " AND issued_on <= ? AND expires_on >= ?",
            (int(author["id"]), starts_on.isoformat(), starts_on.isoformat()),
        ).fetchone()
        if str(author["status"]) != "active" or (
            str(author["role"]) not in PLAN_AUTHOR_ROLES and int(qualified["total"]) == 0
        ):
            raise PermissionRuleError(
                f"care plan author {created_by_slug} must be an active vet, vet-nurse,"
                " or hold a medication qualification valid on the start date"
            )
        cursor = conn.execute(
            "INSERT INTO care_plans"
            " (patient_id, created_by_id, status, feeding_instructions,"
            "  starts_on, ends_on, created_at, updated_at)"
            " VALUES (?, ?, 'draft', ?, ?, ?, ?, ?)",
            (
                int(patient["id"]),
                int(author["id"]),
                feeding_instructions.strip(),
                starts_on.isoformat(),
                ends_on.isoformat(),
                stamp,
                stamp,
            ),
        )
        plan_id = int(cursor.lastrowid or 0)
        for item in validated:
            conn.execute(
                "INSERT INTO medication_items"
                " (care_plan_id, name, dose_milli_mg_per_kg, frequency_hours, route)"
                " VALUES (?, ?, ?, ?, ?)",
                (
                    plan_id,
                    item.name,
                    item.dose_milli_mg_per_kg,
                    item.frequency_hours,
                    item.route,
                ),
            )
        store.audit(
            actor=actor,
            action="care-plan:create",
            entity="patient",
            entity_id=patient_code,
            detail=f"plan={plan_id} by {created_by_slug}",
            now=now,
        )
    return get_care_plan(store, plan_id)


def transition_care_plan(
    store: Store,
    *,
    actor: str,
    plan_id: int,
    new_status: str,
    now: datetime | None = None,
) -> CarePlan:
    actor = require_actor(actor)
    require_choice(new_status, CARE_PLAN_STATUSES, field="status")
    stamp = format_timestamp(now if now is not None else datetime.now(timezone.utc))
    with store.transaction() as conn:
        row = conn.execute(
            "SELECT care_plans.status, care_plans.patient_id,"
            " patients.code AS patient_code, patients.status AS patient_status"
            " FROM care_plans JOIN patients ON patients.id = care_plans.patient_id"
            " WHERE care_plans.id = ?",
            (plan_id,),
        ).fetchone()
        if row is None:
            raise NotFoundError(f"no such care plan: {plan_id}")
        current = str(row["status"])
        if new_status == current:
            raise StateTransitionError(f"care plan {plan_id} is already {new_status}")
        if new_status not in _ALLOWED_TRANSITIONS[current]:
            raise StateTransitionError(
                f"care plan {plan_id} cannot move from {current} to {new_status}"
            )
        if new_status == "active" and str(row["patient_status"]) in TERMINAL_STATUSES:
            raise StateTransitionError(
                f"patient {row['patient_code']} is {row['patient_status']};"
                " a plan cannot be activated"
            )
        superseded: list[int] = []
        if new_status == "active":
            others = conn.execute(
                "SELECT id FROM care_plans WHERE patient_id = ? AND status = 'active' AND id != ?",
                (int(row["patient_id"]), plan_id),
            ).fetchall()
            superseded = [int(other["id"]) for other in others]
            conn.execute(
                "UPDATE care_plans SET status = 'completed', updated_at = ?"
                " WHERE patient_id = ? AND status = 'active' AND id != ?",
                (stamp, int(row["patient_id"]), plan_id),
            )
        conn.execute(
            "UPDATE care_plans SET status = ?, updated_at = ? WHERE id = ?",
            (new_status, stamp, plan_id),
        )
        detail = f"plan={plan_id} {current} -> {new_status}"
        if superseded:
            detail += f"; superseded {','.join(str(item) for item in superseded)}"
        store.audit(
            actor=actor,
            action=f"care-plan:{new_status}",
            entity="patient",
            entity_id=str(row["patient_code"]),
            detail=detail,
            now=now,
        )
    return get_care_plan(store, plan_id)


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
