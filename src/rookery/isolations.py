"""Isolation: the declared protocol applied to one diagnosis.

Starting isolation derives its end date and PPE level from the
condition protocol and flags the patient quarantined in the same
transaction, so housing rules and disease rules cannot disagree.
A patient housed outside a quarantine enclosure must move first;
isolation never silently relocates an animal.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from rookery.clearance import consecutive_negatives
from rookery.errors import ConflictError, InvalidInputError
from rookery.records import DictRecord, fetch_record, list_records
from rookery.store import Store, insert_row
from rookery.validation import (
    current_moment,
    require_actor,
    require_name,
    require_not_future_date,
    stamp_now,
)

ISOLATION_STATUSES = ("active", "completed", "breached")

_SELECT = (
    "SELECT isolations.id, isolations.diagnosis_id, patients.code AS patient_code,"
    " conditions.slug AS condition_slug, isolations.starts_on, isolations.ends_on,"
    " isolations.ppe_level, isolations.status, isolations.breach_reason,"
    " isolations.completed_on, isolations.created_at, isolations.updated_at"
    " FROM isolations"
    " JOIN diagnoses ON diagnoses.id = isolations.diagnosis_id"
    " JOIN patients ON patients.id = diagnoses.patient_id"
    " JOIN conditions ON conditions.id = diagnoses.condition_id"
)


@dataclass(frozen=True)
class Isolation(DictRecord):
    id: int
    diagnosis_id: int
    patient_code: str
    condition_slug: str
    starts_on: str
    ends_on: str
    ppe_level: str
    status: str
    breach_reason: str
    completed_on: str | None
    created_at: str
    updated_at: str

    def is_overdue(self, on: date) -> bool:
        """Active past its protocol end: clearance is owed, not assumed."""
        return self.status == "active" and on.isoformat() > self.ends_on


def get_isolation(store: Store, isolation_id: int) -> Isolation:
    return fetch_record(
        store.connection,
        Isolation,
        f"{_SELECT} WHERE isolations.id = ?",
        (isolation_id,),
        label="isolation",
        key=isolation_id,
    )


def start_isolation(
    store: Store,
    *,
    actor: str,
    diagnosis_id: int,
    starts_on: date,
    now: datetime | None = None,
) -> Isolation:
    actor = require_actor(actor)
    require_not_future_date(starts_on, current_moment(now), field="starts_on")
    stamp = stamp_now(now)
    with store.transaction() as conn:
        row = conn.execute(
            "SELECT diagnoses.status, diagnoses.diagnosed_on, diagnoses.patient_id,"
            " patients.code AS patient_code, patients.enclosure_id,"
            " conditions.slug AS condition_slug, conditions.isolation_days,"
            " conditions.ppe_level, enclosures.slug AS enclosure_slug,"
            " enclosures.status AS enclosure_status"
            " FROM diagnoses"
            " JOIN patients ON patients.id = diagnoses.patient_id"
            " JOIN conditions ON conditions.id = diagnoses.condition_id"
            " LEFT JOIN enclosures ON enclosures.id = patients.enclosure_id"
            " WHERE diagnoses.id = ?",
            (diagnosis_id,),
        ).fetchone()
        if row is None:
            raise InvalidInputError(f"no such diagnosis: {diagnosis_id}")
        if str(row["status"]) not in ("suspected", "confirmed"):
            raise ConflictError(
                f"diagnosis {diagnosis_id} is {row['status']}; isolation needs an open case"
            )
        if starts_on.isoformat() < str(row["diagnosed_on"]):
            raise InvalidInputError(
                f"starts_on {starts_on} is before diagnosis {row['diagnosed_on']}"
            )
        if row["enclosure_id"] is not None and str(row["enclosure_status"]) != "quarantine":
            raise ConflictError(
                f"patient {row['patient_code']} is housed in {row['enclosure_slug']}"
                f" ({row['enclosure_status']}); move to quarantine before isolation"
            )
        active = conn.execute(
            "SELECT id FROM isolations WHERE diagnosis_id = ? AND status = 'active'",
            (diagnosis_id,),
        ).fetchone()
        if active is not None:
            raise ConflictError(f"diagnosis {diagnosis_id} already has active isolation")
        ends_on = starts_on + timedelta(days=int(row["isolation_days"]))
        isolation_id = insert_row(
            conn,
            "isolations",
            {
                "diagnosis_id": diagnosis_id,
                "starts_on": starts_on.isoformat(),
                "ends_on": ends_on.isoformat(),
                "ppe_level": str(row["ppe_level"]),
                "status": "active",
                "breach_reason": "",
                "completed_on": None,
                "created_at": stamp,
                "updated_at": stamp,
            },
        )
        conn.execute(
            "UPDATE patients SET quarantined = 1, updated_at = ? WHERE id = ?",
            (stamp, int(row["patient_id"])),
        )
        store.audit(
            actor,
            "isolation:start",
            "patient",
            str(row["patient_code"]),
            f"{row['condition_slug']} until {ends_on}",
            now,
        )
    return get_isolation(store, isolation_id)


def breach_isolation(
    store: Store,
    *,
    actor: str,
    isolation_id: int,
    reason: str,
    now: datetime | None = None,
) -> Isolation:
    """Record a protocol breach; the case stays open and quarantined."""
    actor = require_actor(actor)
    reason = require_name(reason, field="breach reason")
    with store.transaction() as conn:
        cursor = conn.execute(
            "UPDATE isolations SET status = 'breached', breach_reason = ?,"
            " updated_at = ? WHERE id = ? AND status = 'active'",
            (reason, stamp_now(now), isolation_id),
        )
        if cursor.rowcount == 0:
            current = get_isolation(store, isolation_id)
            raise ConflictError(
                f"isolation {isolation_id} is {current.status}; only active can breach"
            )
        store.audit(actor, "isolation:breach", "isolation", str(isolation_id), reason, now)
    return get_isolation(store, isolation_id)


def complete_isolation(
    store: Store,
    *,
    actor: str,
    isolation_id: int,
    completed_on: date,
    now: datetime | None = None,
) -> Isolation:
    """End isolation only when protocol days and negatives both pass.

    Completing also clears the diagnosis and lifts quarantine when
    no other active isolation holds the patient, all in one lock.
    """
    actor = require_actor(actor)
    require_not_future_date(completed_on, current_moment(now), field="completed_on")
    stamp = stamp_now(now)
    with store.transaction() as conn:
        row = conn.execute(
            "SELECT isolations.status, isolations.ends_on, isolations.diagnosis_id,"
            " diagnoses.patient_id, patients.code AS patient_code,"
            " conditions.clearance_negatives"
            " FROM isolations"
            " JOIN diagnoses ON diagnoses.id = isolations.diagnosis_id"
            " JOIN patients ON patients.id = diagnoses.patient_id"
            " JOIN conditions ON conditions.id = diagnoses.condition_id"
            " WHERE isolations.id = ?",
            (isolation_id,),
        ).fetchone()
        if row is None:
            raise InvalidInputError(f"no such isolation: {isolation_id}")
        if str(row["status"]) != "active":
            raise ConflictError(f"isolation {isolation_id} is {row['status']}")
        if completed_on.isoformat() < str(row["ends_on"]):
            raise ConflictError(
                f"isolation runs until {row['ends_on']}; cannot complete {completed_on}"
            )
        negatives = consecutive_negatives(store, int(row["diagnosis_id"]))
        required = int(row["clearance_negatives"])
        if negatives < required:
            raise ConflictError(
                f"clearance needs {required} consecutive negatives; has {negatives}"
            )
        conn.execute(
            "UPDATE isolations SET status = 'completed', completed_on = ?,"
            " updated_at = ? WHERE id = ?",
            (completed_on.isoformat(), stamp, isolation_id),
        )
        conn.execute(
            "UPDATE diagnoses SET status = 'cleared', updated_at = ? WHERE id = ?",
            (stamp, int(row["diagnosis_id"])),
        )
        others = conn.execute(
            "SELECT COUNT(*) AS total FROM isolations"
            " JOIN diagnoses ON diagnoses.id = isolations.diagnosis_id"
            " WHERE diagnoses.patient_id = ? AND isolations.status = 'active'",
            (int(row["patient_id"]),),
        ).fetchone()
        if int(others["total"]) == 0:
            conn.execute(
                "UPDATE patients SET quarantined = 0, updated_at = ? WHERE id = ?",
                (stamp, int(row["patient_id"])),
            )
        store.audit(
            actor,
            "isolation:complete",
            "patient",
            str(row["patient_code"]),
            f"negatives={negatives}",
            now,
        )
    return get_isolation(store, isolation_id)


def list_isolations(store: Store, *, status: str | None = None) -> list[Isolation]:
    if status is not None and status not in ISOLATION_STATUSES:
        raise InvalidInputError(f"status must be one of: {', '.join(ISOLATION_STATUSES)}")
    return list_records(
        store.connection,
        Isolation,
        f"{_SELECT} WHERE (? IS NULL OR isolations.status = ?)"
        " ORDER BY isolations.ends_on, isolations.id",
        (status, status),
    )
