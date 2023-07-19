"""Weight history: append-only weighings per patient.

``patients.weight_g`` is the weight recorded on admission and never
changes. Every later weighing is a new row here; the current weight is
derived as the latest row by ``recorded_at`` (then id, so a late-entered
older weighing never displaces a newer one). Nothing is edited or
deleted, so a dosing or release decision can always be traced to the
weighing it was based on.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone

from rookery.errors import InvalidInputError, NotFoundError, StateTransitionError
from rookery.patients import TERMINAL_STATUSES
from rookery.store import Store
from rookery.validation import (
    format_timestamp,
    parse_timestamp,
    require_actor,
    require_positive_int,
)

RELEASE_WEIGHT_STATUSES = ("met", "not-met", "unknown")


@dataclass(frozen=True)
class WeightRecord:
    id: int
    patient_code: str
    weight_g: int
    recorded_at: str
    actor: str
    note: str
    created_at: str

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "patient_code": self.patient_code,
            "weight_g": self.weight_g,
            "recorded_at": self.recorded_at,
            "actor": self.actor,
            "note": self.note,
            "created_at": self.created_at,
        }


@dataclass(frozen=True)
class WeightSummary:
    patient_code: str
    admission_weight_g: int | None
    current_weight_g: int | None
    previous_weight_g: int | None
    change_from_admission_g: int | None
    change_from_admission_bp: int | None
    change_from_previous_g: int | None
    change_from_previous_bp: int | None
    record_count: int
    release_min_weight_g: int | None
    release_weight_status: str

    def to_dict(self) -> dict[str, object]:
        return {
            "patient_code": self.patient_code,
            "admission_weight_g": self.admission_weight_g,
            "current_weight_g": self.current_weight_g,
            "previous_weight_g": self.previous_weight_g,
            "change_from_admission_g": self.change_from_admission_g,
            "change_from_admission_bp": self.change_from_admission_bp,
            "change_from_previous_g": self.change_from_previous_g,
            "change_from_previous_bp": self.change_from_previous_bp,
            "record_count": self.record_count,
            "release_min_weight_g": self.release_min_weight_g,
            "release_weight_status": self.release_weight_status,
        }


def _from_row(row: sqlite3.Row) -> WeightRecord:
    return WeightRecord(
        id=int(row["id"]),
        patient_code=str(row["patient_code"]),
        weight_g=int(row["weight_g"]),
        recorded_at=str(row["recorded_at"]),
        actor=str(row["actor"]),
        note=str(row["note"]),
        created_at=str(row["created_at"]),
    )


def _basis_points(change_g: int, base_g: int) -> int:
    """Change in basis points, truncated toward zero, integer-exact."""
    magnitude = abs(change_g) * 10000 // base_g
    return magnitude if change_g >= 0 else -magnitude


def _change(current: int | None, base: int | None) -> tuple[int | None, int | None]:
    if current is None or base is None:
        return None, None
    change = current - base
    return change, _basis_points(change, base)


def record_weight(
    store: Store,
    *,
    actor: str,
    patient_code: str,
    weight_g: int,
    recorded_at: datetime,
    note: str = "",
    now: datetime | None = None,
) -> WeightRecord:
    actor = require_actor(actor)
    require_positive_int(weight_g, field="weight_g")
    recorded_stamp = format_timestamp(recorded_at)
    moment = now if now is not None else datetime.now(timezone.utc)
    if recorded_at > moment:
        raise InvalidInputError(f"recorded_at is in the future: {recorded_stamp}")
    stamp = format_timestamp(moment)
    with store.transaction() as conn:
        patient = conn.execute(
            "SELECT id, status, admitted_at FROM patients WHERE code = ?",
            (patient_code,),
        ).fetchone()
        if patient is None:
            raise NotFoundError(f"no such patient: {patient_code}")
        if str(patient["status"]) in TERMINAL_STATUSES:
            raise StateTransitionError(
                f"patient {patient_code} is {patient['status']}; the record is closed"
            )
        admitted_at = parse_timestamp(str(patient["admitted_at"]), field="admitted_at")
        if recorded_at < admitted_at:
            raise InvalidInputError(
                f"recorded_at {recorded_stamp} is before admission {patient['admitted_at']}"
            )
        cursor = conn.execute(
            "INSERT INTO weight_records"
            " (patient_id, weight_g, recorded_at, actor, note, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (int(patient["id"]), weight_g, recorded_stamp, actor, note.strip(), stamp),
        )
        record_id = int(cursor.lastrowid or 0)
        store.audit(
            actor=actor,
            action="weigh",
            entity="patient",
            entity_id=patient_code,
            detail=f"{weight_g}g at {recorded_stamp}",
            now=now,
        )
    row = store.connection.execute(
        "SELECT weight_records.*, patients.code AS patient_code FROM weight_records"
        " JOIN patients ON patients.id = weight_records.patient_id"
        " WHERE weight_records.id = ?",
        (record_id,),
    ).fetchone()
    return _from_row(row)


def list_weights(store: Store, patient_code: str) -> list[WeightRecord]:
    exists = store.connection.execute(
        "SELECT id FROM patients WHERE code = ?", (patient_code,)
    ).fetchone()
    if exists is None:
        raise NotFoundError(f"no such patient: {patient_code}")
    rows = store.connection.execute(
        "SELECT weight_records.*, patients.code AS patient_code FROM weight_records"
        " JOIN patients ON patients.id = weight_records.patient_id"
        " WHERE patients.code = ?"
        " ORDER BY weight_records.recorded_at, weight_records.id",
        (patient_code,),
    ).fetchall()
    return [_from_row(row) for row in rows]


def weight_summary(store: Store, patient_code: str) -> WeightSummary:
    patient = store.connection.execute(
        "SELECT patients.weight_g AS admission_weight_g,"
        " species.release_min_weight_g AS release_min_weight_g"
        " FROM patients JOIN species ON species.id = patients.species_id"
        " WHERE patients.code = ?",
        (patient_code,),
    ).fetchone()
    if patient is None:
        raise NotFoundError(f"no such patient: {patient_code}")
    # Latest two weighings only; the database does the ordering, not Python.
    latest = store.connection.execute(
        "SELECT weight_records.weight_g AS weight_g FROM weight_records"
        " JOIN patients ON patients.id = weight_records.patient_id"
        " WHERE patients.code = ?"
        " ORDER BY weight_records.recorded_at DESC, weight_records.id DESC LIMIT 2",
        (patient_code,),
    ).fetchall()
    count_row = store.connection.execute(
        "SELECT COUNT(*) AS total FROM weight_records"
        " JOIN patients ON patients.id = weight_records.patient_id"
        " WHERE patients.code = ?",
        (patient_code,),
    ).fetchone()
    admission = (
        int(patient["admission_weight_g"]) if patient["admission_weight_g"] is not None else None
    )
    threshold = (
        int(patient["release_min_weight_g"])
        if patient["release_min_weight_g"] is not None
        else None
    )
    current = int(latest[0]["weight_g"]) if latest else admission
    if len(latest) == 2:
        previous: int | None = int(latest[1]["weight_g"])
    elif len(latest) == 1:
        previous = admission
    else:
        previous = None
    from_admission_g, from_admission_bp = _change(current, admission)
    from_previous_g, from_previous_bp = _change(current, previous)
    if threshold is None or current is None:
        release_status = "unknown"
    elif current >= threshold:
        release_status = "met"
    else:
        release_status = "not-met"
    return WeightSummary(
        patient_code=patient_code,
        admission_weight_g=admission,
        current_weight_g=current,
        previous_weight_g=previous,
        change_from_admission_g=from_admission_g,
        change_from_admission_bp=from_admission_bp,
        change_from_previous_g=from_previous_g,
        change_from_previous_bp=from_previous_bp,
        record_count=int(count_row["total"]),
        release_min_weight_g=threshold,
        release_weight_status=release_status,
    )


def release_weight_status(store: Store, patient_code: str) -> str:
    """``met``, ``not-met``, or ``unknown`` (no threshold or no weight)."""
    return weight_summary(store, patient_code).release_weight_status
