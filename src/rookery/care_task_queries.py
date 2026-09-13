"""Reading care tasks: the record shape and list/overdue queries.

Generation and completion live in :mod:`rookery.care_tasks`.
``missed`` is derived from the clock at read time, never stored, so
it can never disagree with the due time.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import InvalidInputError, NotFoundError
from rookery.records import DictRecord, row_record
from rookery.store import Store
from rookery.validation import stamp_now

TASK_KINDS = ("feeding", "medication")
TASK_STATUSES = ("pending", "done", "skipped")


@dataclass(frozen=True)
class CareTask(DictRecord):
    id: int
    care_plan_id: int
    patient_code: str
    medication_item_id: int | None
    kind: str
    title: str
    due_at: str
    status: str
    completed_by_slug: str | None
    completed_at: str | None
    dose_milli_mg: int | None
    weight_g: int | None
    skip_reason: str
    created_at: str
    updated_at: str


_SELECT = (
    "SELECT care_tasks.*, patients.code AS patient_code,"
    " people.slug AS completed_by_slug FROM care_tasks"
    " JOIN patients ON patients.id = care_tasks.patient_id"
    " LEFT JOIN people ON people.id = care_tasks.completed_by_id"
)


def get_care_task(store: Store, task_id: int) -> CareTask:
    row = store.connection.execute(f"{_SELECT} WHERE care_tasks.id = ?", (task_id,)).fetchone()
    if row is None:
        raise NotFoundError(f"no such care task: {task_id}")
    return row_record(CareTask, row)


def list_care_tasks(
    store: Store,
    *,
    patient_code: str | None = None,
    status: str | None = None,
    due_on: date | None = None,
) -> list[CareTask]:
    if status is not None and status not in (*TASK_STATUSES, "missed"):
        raise InvalidInputError(f"status must be pending, done, skipped, or missed; got {status!r}")
    due_prefix = due_on.isoformat() if due_on is not None else None
    rows = store.connection.execute(
        f"{_SELECT} WHERE (? IS NULL OR patients.code = ?)"
        " AND (? IS NULL OR substr(care_tasks.due_at, 1, 10) = ?)"
        " AND (? IS NULL OR care_tasks.status = ?"
        "      OR (? = 'missed' AND care_tasks.status = 'pending'"
        "          AND care_tasks.due_at < ?))"
        " ORDER BY care_tasks.due_at, care_tasks.id",
        (
            patient_code,
            patient_code,
            due_prefix,
            due_prefix,
            status,
            status,
            status,
            stamp_now(),
        ),
    ).fetchall()
    return [row_record(CareTask, row) for row in rows]


def overdue_care_tasks(store: Store, *, now: datetime | None = None) -> list[CareTask]:
    """Pending tasks whose due time has passed; derived, never stored."""
    rows = store.connection.execute(
        f"{_SELECT} WHERE care_tasks.status = 'pending' AND care_tasks.due_at < ?"
        " ORDER BY care_tasks.due_at, care_tasks.id",
        (stamp_now(now),),
    ).fetchall()
    return [row_record(CareTask, row) for row in rows]
