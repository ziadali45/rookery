"""Care round writes: generation, completion, and skipping.

Generation is explicit and idempotent: an operator asks for a date
range and tasks are created from the patient's active plan, anchored
at 08:00 UTC on the plan start date and repeating at each
medication's frequency. Re-running the same range creates nothing
twice, because a task's identity is its plan, item, kind, and due
time. Reads live in :mod:`rookery.care_task_queries`.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone

from rookery.care_plan_queries import active_care_plan
from rookery.care_task_queries import CareTask, get_care_task
from rookery.errors import (
    ConflictError,
    InvalidInputError,
    NotFoundError,
    PermissionRuleError,
    StateTransitionError,
)
from rookery.medications import dose_milli_mg
from rookery.records import DictRecord
from rookery.store import Store
from rookery.validation import (
    current_moment,
    format_timestamp,
    require_actor,
    require_name,
    stamp_now,
)
from rookery.weights import weight_summary

ROUND_ANCHOR = time(8, 0)


@dataclass(frozen=True)
class GenerationResult(DictRecord):
    patient_code: str
    care_plan_id: int
    created: int
    already_existed: int


def _due_times(
    anchor: datetime, frequency_hours: int, start: datetime, end: datetime
) -> list[datetime]:
    """Due times from ``anchor`` repeating, inside [start, end)."""
    step = timedelta(hours=frequency_hours)
    due = anchor
    if due < start:
        skipped = (start - due) // step
        due += skipped * step
        while due < start:
            due += step
    times: list[datetime] = []
    while due < end:
        times.append(due)
        due += step
    return times


def generate_care_tasks(
    store: Store,
    *,
    actor: str,
    patient_code: str,
    from_date: date,
    to_date: date,
    now: datetime | None = None,
) -> GenerationResult:
    actor = require_actor(actor)
    if to_date < from_date:
        raise InvalidInputError(f"to_date {to_date} is before from_date {from_date}")
    plan = active_care_plan(store, patient_code)
    if plan is None:
        raise ConflictError(f"patient {patient_code} has no active care plan")
    plan_start = date.fromisoformat(plan.starts_on)
    plan_end = date.fromisoformat(plan.ends_on)
    if from_date < plan_start or to_date > plan_end:
        raise InvalidInputError(
            f"range {from_date} to {to_date} is outside the active plan"
            f" window {plan.starts_on} to {plan.ends_on}"
        )
    anchor = datetime.combine(plan_start, ROUND_ANCHOR, tzinfo=timezone.utc)
    window_start = datetime.combine(from_date, time.min, tzinfo=timezone.utc)
    window_end = datetime.combine(to_date + timedelta(days=1), time.min, tzinfo=timezone.utc)
    planned: list[tuple[int | None, str, str, datetime]] = []
    if plan.feeding_instructions:
        for due in _due_times(anchor, 24, window_start, window_end):
            planned.append((None, "feeding", plan.feeding_instructions, due))
    for item in plan.medications:
        for due in _due_times(anchor, item.frequency_hours, window_start, window_end):
            planned.append((item.id, "medication", item.name, due))
    stamp = stamp_now(now)
    created = 0
    with store.transaction() as conn:
        patient_id = conn.execute(
            "SELECT id FROM patients WHERE code = ?", (patient_code,)
        ).fetchone()["id"]
        for item_id, kind, title, due in planned:
            cursor = conn.execute(
                "INSERT OR IGNORE INTO care_tasks"
                " (care_plan_id, patient_id, medication_item_id, kind, title, due_at,"
                "  status, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?, 'pending', ?, ?)",
                (
                    plan.id,
                    int(patient_id),
                    item_id,
                    kind,
                    title,
                    format_timestamp(due),
                    stamp,
                    stamp,
                ),
            )
            created += cursor.rowcount
        store.audit(
            actor=actor,
            action="round:generate",
            entity="patient",
            entity_id=patient_code,
            detail=f"plan={plan.id} {from_date} to {to_date} created={created}",
            now=now,
        )
    return GenerationResult(
        patient_code=patient_code,
        care_plan_id=plan.id,
        created=created,
        already_existed=len(planned) - created,
    )


def complete_care_task(
    store: Store,
    *,
    actor: str,
    task_id: int,
    completed_by_slug: str,
    completed_at: datetime | None = None,
    now: datetime | None = None,
) -> CareTask:
    """Complete a pending task, snapshotting dose and weight for medication.

    Medication tasks require an active vet, vet-nurse, or a medication
    qualification valid on the task's due date. The dose is computed from
    the current derived weight and stored, so later weighings never
    rewrite what was actually given.
    """
    actor = require_actor(actor)
    stamp = format_timestamp(current_moment(completed_at))
    with store.transaction() as conn:
        task = conn.execute(
            "SELECT care_tasks.*, patients.code AS patient_code,"
            " medication_items.dose_milli_mg_per_kg AS dose_rate"
            " FROM care_tasks JOIN patients ON patients.id = care_tasks.patient_id"
            " LEFT JOIN medication_items"
            "   ON medication_items.id = care_tasks.medication_item_id"
            " WHERE care_tasks.id = ?",
            (task_id,),
        ).fetchone()
        if task is None:
            raise NotFoundError(f"no such care task: {task_id}")
        if str(task["status"]) != "pending":
            raise StateTransitionError(f"care task {task_id} is already {task['status']}")
        person = conn.execute(
            "SELECT id, role, status FROM people WHERE slug = ?", (completed_by_slug,)
        ).fetchone()
        if person is None:
            raise NotFoundError(f"no such person: {completed_by_slug}")
        if str(person["status"]) != "active":
            raise PermissionRuleError(f"person {completed_by_slug} is not active")
        dose: int | None = None
        weight: int | None = None
        if str(task["kind"]) == "medication":
            due_date = str(task["due_at"])[:10]
            qualified = conn.execute(
                "SELECT COUNT(*) AS total FROM qualifications WHERE person_id = ?"
                " AND kind = 'medication' AND issued_on <= ? AND expires_on >= ?",
                (int(person["id"]), due_date, due_date),
            ).fetchone()
            if str(person["role"]) not in ("vet", "vet-nurse") and int(qualified["total"]) == 0:
                raise PermissionRuleError(
                    f"{completed_by_slug} may not give medication on {due_date}:"
                    " vet, vet-nurse, or a valid medication qualification required"
                )
            weight = weight_summary(store, str(task["patient_code"])).current_weight_g
            if weight is None:
                raise ConflictError(
                    f"current weight of patient {task['patient_code']} is unknown;"
                    " weigh the patient before dosing"
                )
            dose = dose_milli_mg(int(task["dose_rate"]), weight)
        conn.execute(
            "UPDATE care_tasks SET status = 'done', completed_by_id = ?,"
            " completed_at = ?, dose_milli_mg = ?, weight_g = ?, updated_at = ?"
            " WHERE id = ?",
            (int(person["id"]), stamp, dose, weight, stamp, task_id),
        )
        store.audit(
            actor=actor,
            action="round:complete",
            entity="patient",
            entity_id=str(task["patient_code"]),
            detail=f"task={task_id} by {completed_by_slug} dose_milli_mg={dose}",
            now=now,
        )
    return get_care_task(store, task_id)


def skip_care_task(
    store: Store, *, actor: str, task_id: int, reason: str, now: datetime | None = None
) -> CareTask:
    """Skip a pending task with a required, audited reason.

    Skipping is a clinical decision (patient refused food, dose held on
    veterinary advice), so the reason is part of the record, never blank.
    """
    actor = require_actor(actor)
    reason = require_name(reason, field="skip reason")
    stamp = stamp_now(now)
    with store.transaction() as conn:
        task = conn.execute(
            "SELECT care_tasks.status, patients.code AS patient_code FROM care_tasks"
            " JOIN patients ON patients.id = care_tasks.patient_id WHERE care_tasks.id = ?",
            (task_id,),
        ).fetchone()
        if task is None:
            raise NotFoundError(f"no such care task: {task_id}")
        if str(task["status"]) != "pending":
            raise StateTransitionError(f"care task {task_id} is already {task['status']}")
        conn.execute(
            "UPDATE care_tasks SET status = 'skipped', skip_reason = ?, updated_at = ?"
            " WHERE id = ?",
            (reason, stamp, task_id),
        )
        store.audit(
            actor=actor,
            action="round:skip",
            entity="patient",
            entity_id=str(task["patient_code"]),
            detail=f"task={task_id} reason={reason}",
            now=now,
        )
    return get_care_task(store, task_id)
