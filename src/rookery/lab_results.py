"""Laboratory results: append-only measured values for a patient.

The flag is derived at read time from the species reference range, so
correcting a range re-flags history honestly instead of freezing a
judgement made with wrong knowledge. Results are never edited; a
re-measurement is a new row.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from rookery.errors import InvalidInputError
from rookery.lab_types import require_lab_test_type_id
from rookery.patient_refs import require_open_patient, require_patient_id
from rookery.people import require_active_person
from rookery.records import DictRecord, fetch_record, list_records
from rookery.store import Store, insert_row
from rookery.validation import (
    current_moment,
    format_timestamp,
    parse_timestamp,
    require_actor,
    require_not_future_timestamp,
)

RECORDER_ROLES = frozenset({"vet", "vet-nurse", "keeper"})
_SELECT = (
    "SELECT lab_results.*, patients.code AS patient_code,"
    " lab_test_types.slug AS test_type_slug, lab_test_types.unit AS unit,"
    " people.slug AS recorded_by_slug,"
    " reviewer.slug AS reviewed_by_slug,"
    " CASE WHEN ranges.id IS NULL THEN 'unknown'"
    " WHEN lab_results.value_milli < ranges.low_milli THEN 'low'"
    " WHEN lab_results.value_milli > ranges.high_milli THEN 'high'"
    " ELSE 'normal' END AS flag"
    " FROM lab_results"
    " JOIN patients ON patients.id = lab_results.patient_id"
    " JOIN lab_test_types ON lab_test_types.id = lab_results.test_type_id"
    " JOIN people ON people.id = lab_results.recorded_by_id"
    " LEFT JOIN people reviewer ON reviewer.id = lab_results.reviewed_by_id"
    " LEFT JOIN lab_reference_ranges ranges"
    " ON ranges.test_type_id = lab_results.test_type_id"
    " AND ranges.species_id = patients.species_id"
)


@dataclass(frozen=True)
class LabResult(DictRecord):
    id: int
    patient_code: str
    test_type_slug: str
    unit: str
    value_milli: int
    flag: str
    sampled_at: str
    recorded_by_slug: str
    note: str
    reviewed_by_slug: str | None
    reviewed_at: str | None
    created_at: str


def get_lab_result(store: Store, result_id: int) -> LabResult:
    return fetch_record(
        store.connection,
        LabResult,
        f"{_SELECT} WHERE lab_results.id = ?",
        (result_id,),
        label="lab result",
        key=result_id,
    )


def record_lab_result(
    store: Store,
    *,
    actor: str,
    patient_code: str,
    test_type_slug: str,
    value_milli: int,
    sampled_at: datetime,
    recorded_by_slug: str,
    note: str = "",
    now: datetime | None = None,
) -> LabResult:
    actor = require_actor(actor)
    moment = current_moment(now)
    sampled_stamp = require_not_future_timestamp(sampled_at, moment, field="sampled_at")
    with store.transaction() as conn:
        patient = require_open_patient(conn, patient_code)
        admitted = parse_timestamp(str(patient["admitted_at"]), field="admitted_at")
        if sampled_at < admitted:
            raise InvalidInputError(f"sampled_at {sampled_stamp} is before admission")
        type_id = require_lab_test_type_id(conn, test_type_slug)
        recorder = require_active_person(
            conn, recorded_by_slug, roles=RECORDER_ROLES, label="recorder"
        )
        result_id = insert_row(
            conn,
            "lab_results",
            {
                "patient_id": int(patient["id"]),
                "test_type_id": type_id,
                "value_milli": value_milli,
                "sampled_at": sampled_stamp,
                "recorded_by_id": int(recorder["id"]),
                "note": note.strip(),
                "created_at": format_timestamp(moment),
            },
        )
        store.audit(
            actor=actor,
            action="lab-result",
            entity="patient",
            entity_id=patient_code,
            detail=f"{test_type_slug}={value_milli}",
            now=now,
        )
    return get_lab_result(store, result_id)


def review_lab_result(
    store: Store,
    *,
    actor: str,
    result_id: int,
    reviewer_slug: str,
    now: datetime | None = None,
) -> LabResult:
    """Vet sign-off; a second review is refused, not overwritten."""
    actor = require_actor(actor)
    moment = current_moment(now)
    with store.transaction() as conn:
        reviewer = require_active_person(
            conn, reviewer_slug, roles=frozenset({"vet"}), label="reviewer"
        )
        cursor = conn.execute(
            "UPDATE lab_results SET reviewed_by_id = ?, reviewed_at = ?"
            " WHERE id = ? AND reviewed_by_id IS NULL",
            (int(reviewer["id"]), format_timestamp(moment), result_id),
        )
        if cursor.rowcount == 0:
            existing = get_lab_result(store, result_id)
            raise InvalidInputError(
                f"lab result {result_id} already reviewed by {existing.reviewed_by_slug}"
            )
        store.audit(
            actor=actor,
            action="lab-review",
            entity="lab_result",
            entity_id=str(result_id),
            detail=f"by {reviewer_slug}",
            now=now,
        )
    return get_lab_result(store, result_id)


def list_abnormal_lab_results(store: Store, *, unreviewed_only: bool = True) -> list[LabResult]:
    """Low/high results across open patients, oldest sample first."""
    return list_records(
        store.connection,
        LabResult,
        f"{_SELECT} WHERE flag IN ('low', 'high')"
        " AND (? = 0 OR lab_results.reviewed_by_id IS NULL)"
        " ORDER BY lab_results.sampled_at, lab_results.id",
        (1 if unreviewed_only else 0,),
    )


def list_lab_results(store: Store, patient_code: str) -> list[LabResult]:
    require_patient_id(store, patient_code)
    return list_records(
        store.connection,
        LabResult,
        f"{_SELECT} WHERE patients.code = ? ORDER BY lab_results.sampled_at, lab_results.id",
        (patient_code,),
    )
