"""Examinations: append-only clinical assessments of a patient.

An examination is a dated observation by an active veterinarian or
veterinary nurse. Rows are never edited: a changed assessment is a new
examination, so the clinical reasoning behind a care plan can always be
traced. Temperature is stored in milli-degrees Celsius so values stay
exact integers end to end.
"""

from __future__ import annotations

import sqlite3
from dataclasses import asdict, dataclass
from datetime import datetime, timezone

from rookery.errors import (
    InvalidInputError,
    NotFoundError,
    PermissionRuleError,
    StateTransitionError,
)
from rookery.patients import TERMINAL_STATUSES
from rookery.store import Store
from rookery.validation import (
    format_timestamp,
    parse_timestamp,
    require_actor,
    require_choice,
    require_name,
)

PROGNOSES = ("guarded", "fair", "good", "excellent")
EXAMINER_ROLES = frozenset({"vet", "vet-nurse"})


@dataclass(frozen=True)
class Examination:
    id: int
    patient_code: str
    examiner_slug: str
    examined_at: str
    findings: str
    diagnosis: str
    prognosis: str
    body_condition: int
    hydration_percent: int | None
    temperature_milli_c: int | None
    created_at: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


_SELECT = (
    "SELECT examinations.*, patients.code AS patient_code,"
    " people.slug AS examiner_slug FROM examinations"
    " JOIN patients ON patients.id = examinations.patient_id"
    " JOIN people ON people.id = examinations.examiner_id"
)


def _from_row(row: sqlite3.Row) -> Examination:
    return Examination(
        id=int(row["id"]),
        patient_code=str(row["patient_code"]),
        examiner_slug=str(row["examiner_slug"]),
        examined_at=str(row["examined_at"]),
        findings=str(row["findings"]),
        diagnosis=str(row["diagnosis"]),
        prognosis=str(row["prognosis"]),
        body_condition=int(row["body_condition"]),
        hydration_percent=(
            int(row["hydration_percent"]) if row["hydration_percent"] is not None else None
        ),
        temperature_milli_c=(
            int(row["temperature_milli_c"]) if row["temperature_milli_c"] is not None else None
        ),
        created_at=str(row["created_at"]),
    )


def _require_range(value: int, *, field: str, low: int, high: int) -> None:
    if not low <= value <= high:
        raise InvalidInputError(f"{field} must be between {low} and {high}: {value}")


def record_examination(
    store: Store,
    *,
    actor: str,
    patient_code: str,
    examiner_slug: str,
    examined_at: datetime,
    findings: str,
    prognosis: str,
    body_condition: int,
    diagnosis: str = "",
    hydration_percent: int | None = None,
    temperature_milli_c: int | None = None,
    now: datetime | None = None,
) -> Examination:
    actor = require_actor(actor)
    findings = require_name(findings, field="findings")
    require_choice(prognosis, PROGNOSES, field="prognosis")
    _require_range(body_condition, field="body_condition", low=1, high=9)
    if hydration_percent is not None:
        _require_range(hydration_percent, field="hydration_percent", low=0, high=100)
    if temperature_milli_c is not None:
        _require_range(temperature_milli_c, field="temperature_milli_c", low=25000, high=47000)
    examined_stamp = format_timestamp(examined_at)
    moment = now if now is not None else datetime.now(timezone.utc)
    if examined_at > moment:
        raise InvalidInputError(f"examined_at is in the future: {examined_stamp}")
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
        if examined_at < admitted_at:
            raise InvalidInputError(
                f"examined_at {examined_stamp} is before admission {patient['admitted_at']}"
            )
        examiner = conn.execute(
            "SELECT id, role, status FROM people WHERE slug = ?", (examiner_slug,)
        ).fetchone()
        if examiner is None:
            raise NotFoundError(f"no such person: {examiner_slug}")
        if str(examiner["status"]) != "active" or str(examiner["role"]) not in EXAMINER_ROLES:
            raise PermissionRuleError(
                f"examiner {examiner_slug} must be an active vet or vet-nurse"
            )
        cursor = conn.execute(
            "INSERT INTO examinations"
            " (patient_id, examiner_id, examined_at, findings, diagnosis, prognosis,"
            "  body_condition, hydration_percent, temperature_milli_c, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                int(patient["id"]),
                int(examiner["id"]),
                examined_stamp,
                findings,
                diagnosis.strip(),
                prognosis,
                body_condition,
                hydration_percent,
                temperature_milli_c,
                stamp,
            ),
        )
        examination_id = int(cursor.lastrowid or 0)
        store.audit(
            actor=actor,
            action="examine",
            entity="patient",
            entity_id=patient_code,
            detail=f"by {examiner_slug} prognosis={prognosis}",
            now=now,
        )
    row = store.connection.execute(
        f"{_SELECT} WHERE examinations.id = ?", (examination_id,)
    ).fetchone()
    return _from_row(row)


def list_examinations(store: Store, patient_code: str) -> list[Examination]:
    exists = store.connection.execute(
        "SELECT id FROM patients WHERE code = ?", (patient_code,)
    ).fetchone()
    if exists is None:
        raise NotFoundError(f"no such patient: {patient_code}")
    rows = store.connection.execute(
        f"{_SELECT} WHERE patients.code = ? ORDER BY examinations.examined_at, examinations.id",
        (patient_code,),
    ).fetchall()
    return [_from_row(row) for row in rows]


def latest_examination(store: Store, patient_code: str) -> Examination | None:
    examinations = list_examinations(store, patient_code)
    return examinations[-1] if examinations else None
