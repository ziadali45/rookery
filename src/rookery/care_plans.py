"""Care plan writes: creation and status transitions.

A plan starts as a draft. Activating it explicitly completes any plan
that was active for the same patient, inside the same transaction, so
there is never a moment with two active plans or an unexplained gap.
Reads live in :mod:`rookery.care_plan_queries`.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime

from rookery.care_plan_queries import CARE_PLAN_STATUSES, CarePlan, get_care_plan
from rookery.errors import (
    InvalidInputError,
    NotFoundError,
    PermissionRuleError,
    StateTransitionError,
)
from rookery.medications import MedicationInstruction, validate_medications
from rookery.patient_refs import TERMINAL_STATUSES, require_open_patient
from rookery.store import Store, insert_row
from rookery.validation import require_actor, require_choice, stamp_now

PLAN_AUTHOR_ROLES = frozenset({"vet", "vet-nurse"})

_ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    "draft": frozenset({"active", "cancelled"}),
    "active": frozenset({"completed", "cancelled"}),
    "completed": frozenset(),
    "cancelled": frozenset(),
}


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
    stamp = stamp_now(now)
    with store.transaction() as conn:
        patient = require_open_patient(conn, patient_code)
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
        plan_id = insert_row(
            conn,
            "care_plans",
            {
                "patient_id": int(patient["id"]),
                "created_by_id": int(author["id"]),
                "status": "draft",
                "feeding_instructions": feeding_instructions.strip(),
                "starts_on": starts_on.isoformat(),
                "ends_on": ends_on.isoformat(),
                "created_at": stamp,
                "updated_at": stamp,
            },
        )
        for item in validated:
            insert_row(
                conn,
                "medication_items",
                {
                    "care_plan_id": plan_id,
                    "name": item.name,
                    "dose_milli_mg_per_kg": item.dose_milli_mg_per_kg,
                    "frequency_hours": item.frequency_hours,
                    "route": item.route,
                },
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
    stamp = stamp_now(now)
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
