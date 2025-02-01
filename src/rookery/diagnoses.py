"""Diagnoses: a patient linked to a condition, with a lifecycle.

A diagnosis starts suspected or confirmed and ends ruled-out or
cleared; it is never edited into a different condition. The optional
examination link records which assessment raised it, so the clinical
reasoning stays traceable. One open diagnosis per patient and
condition: a second suspicion is the same case, not a new one.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from rookery.conditions import require_condition
from rookery.errors import ConflictError, InvalidInputError
from rookery.patient_refs import require_open_patient, require_patient_id
from rookery.people import require_active_person
from rookery.records import DictRecord, fetch_record, list_records
from rookery.store import Store, insert_row
from rookery.transitions import transition_id_status
from rookery.validation import (
    current_moment,
    require_actor,
    require_choice,
    require_not_future_date,
    stamp_now,
)

DIAGNOSIS_STATUSES = ("suspected", "confirmed", "ruled-out", "cleared")
OPEN_STATUSES = ("suspected", "confirmed")

_SELECT = (
    "SELECT diagnoses.id, patients.code AS patient_code,"
    " conditions.slug AS condition_slug, diagnoses.examination_id,"
    " diagnoses.diagnosed_on, people.slug AS diagnosed_by_slug,"
    " diagnoses.status, diagnoses.notes, diagnoses.created_at, diagnoses.updated_at"
    " FROM diagnoses"
    " JOIN patients ON patients.id = diagnoses.patient_id"
    " JOIN conditions ON conditions.id = diagnoses.condition_id"
    " JOIN people ON people.id = diagnoses.diagnosed_by_id"
)


@dataclass(frozen=True)
class Diagnosis(DictRecord):
    id: int
    patient_code: str
    condition_slug: str
    examination_id: int | None
    diagnosed_on: str
    diagnosed_by_slug: str
    status: str
    notes: str
    created_at: str
    updated_at: str


def get_diagnosis(store: Store, diagnosis_id: int) -> Diagnosis:
    return fetch_record(
        store.connection,
        Diagnosis,
        f"{_SELECT} WHERE diagnoses.id = ?",
        (diagnosis_id,),
        label="diagnosis",
        key=diagnosis_id,
    )


def record_diagnosis(
    store: Store,
    *,
    actor: str,
    patient_code: str,
    condition_slug: str,
    diagnosed_on: date,
    diagnosed_by_slug: str,
    status: str = "suspected",
    examination_id: int | None = None,
    notes: str = "",
    now: datetime | None = None,
) -> Diagnosis:
    actor = require_actor(actor)
    require_choice(status, OPEN_STATUSES, field="status")
    moment = current_moment(now)
    require_not_future_date(diagnosed_on, moment, field="diagnosed_on")
    stamp = stamp_now(now)
    with store.transaction() as conn:
        patient = require_open_patient(conn, patient_code)
        if diagnosed_on.isoformat() < str(patient["admitted_at"])[:10]:
            raise InvalidInputError(
                f"diagnosed_on {diagnosed_on} is before admission {patient['admitted_at']}"
            )
        condition = require_condition(conn, condition_slug)
        vet = require_active_person(
            conn, diagnosed_by_slug, roles=frozenset({"vet"}), label="diagnosing vet"
        )
        if examination_id is not None:
            exam = conn.execute(
                "SELECT patient_id FROM examinations WHERE id = ?", (examination_id,)
            ).fetchone()
            if exam is None:
                raise InvalidInputError(f"no such examination: {examination_id}")
            if int(exam["patient_id"]) != int(patient["id"]):
                raise InvalidInputError(f"examination {examination_id} belongs to another patient")
        open_case = conn.execute(
            "SELECT id FROM diagnoses WHERE patient_id = ? AND condition_id = ?"
            " AND status IN ('suspected', 'confirmed')",
            (int(patient["id"]), int(condition["id"])),
        ).fetchone()
        if open_case is not None:
            raise ConflictError(
                f"patient {patient_code} already has open diagnosis"
                f" {open_case['id']} for {condition_slug}"
            )
        diagnosis_id = insert_row(
            conn,
            "diagnoses",
            {
                "patient_id": int(patient["id"]),
                "condition_id": int(condition["id"]),
                "examination_id": examination_id,
                "diagnosed_on": diagnosed_on.isoformat(),
                "diagnosed_by_id": int(vet["id"]),
                "status": status,
                "notes": notes.strip(),
                "created_at": stamp,
                "updated_at": stamp,
            },
        )
        store.audit(actor, f"diagnose:{status}", "patient", patient_code, condition_slug, now)
    return get_diagnosis(store, diagnosis_id)


_ALLOWED: dict[str, frozenset[str]] = {
    "suspected": frozenset({"confirmed", "ruled-out"}),
    "confirmed": frozenset({"ruled-out"}),
    "ruled-out": frozenset(),
    "cleared": frozenset(),
}


def transition_diagnosis(
    store: Store,
    *,
    actor: str,
    diagnosis_id: int,
    new_status: str,
    now: datetime | None = None,
) -> Diagnosis:
    """Confirm or rule out; clearing needs the clearance protocol."""
    transition_id_status(
        store,
        table="diagnoses",
        label="diagnosis",
        entity="diagnosis",
        actor=actor,
        row_id=diagnosis_id,
        new_status=new_status,
        statuses=DIAGNOSIS_STATUSES,
        allowed=_ALLOWED,
        now=now,
    )
    return get_diagnosis(store, diagnosis_id)


def list_diagnoses(
    store: Store, patient_code: str, *, status: str | None = None
) -> list[Diagnosis]:
    require_patient_id(store, patient_code)
    if status is not None:
        require_choice(status, DIAGNOSIS_STATUSES, field="status")
    return list_records(
        store.connection,
        Diagnosis,
        f"{_SELECT} WHERE patients.code = ? AND (? IS NULL OR diagnoses.status = ?)"
        " ORDER BY diagnoses.diagnosed_on, diagnoses.id",
        (patient_code, status, status),
    )
