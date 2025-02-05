"""Clearance tests: evidence a diagnosis can end.

Clearance needs consecutive negatives: a positive resets the run,
so the count is derived from the ordered test history every time
rather than stored as a counter that can drift.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import InvalidInputError
from rookery.people import require_active_person
from rookery.records import DictRecord, fetch_record, list_records
from rookery.store import Store, insert_row
from rookery.validation import (
    current_moment,
    require_actor,
    require_choice,
    require_not_future_date,
    stamp_now,
)

RESULTS = ("negative", "positive")
RECORDER_ROLES = frozenset({"vet", "vet-nurse", "keeper"})

_SELECT = (
    "SELECT clearance_tests.id, clearance_tests.diagnosis_id,"
    " patients.code AS patient_code, clearance_tests.tested_on,"
    " clearance_tests.result, clearance_tests.lab_result_id,"
    " people.slug AS recorded_by_slug, clearance_tests.created_at"
    " FROM clearance_tests"
    " JOIN diagnoses ON diagnoses.id = clearance_tests.diagnosis_id"
    " JOIN patients ON patients.id = diagnoses.patient_id"
    " JOIN people ON people.id = clearance_tests.recorded_by_id"
)


@dataclass(frozen=True)
class ClearanceTest(DictRecord):
    id: int
    diagnosis_id: int
    patient_code: str
    tested_on: str
    result: str
    lab_result_id: int | None
    recorded_by_slug: str
    created_at: str


def record_clearance_test(
    store: Store,
    *,
    actor: str,
    diagnosis_id: int,
    tested_on: date,
    result: str,
    recorded_by_slug: str,
    lab_result_id: int | None = None,
    now: datetime | None = None,
) -> ClearanceTest:
    actor = require_actor(actor)
    require_choice(result, RESULTS, field="result")
    require_not_future_date(tested_on, current_moment(now), field="tested_on")
    with store.transaction() as conn:
        diagnosis = conn.execute(
            "SELECT diagnoses.status, diagnoses.diagnosed_on, diagnoses.patient_id,"
            " patients.code AS patient_code FROM diagnoses"
            " JOIN patients ON patients.id = diagnoses.patient_id"
            " WHERE diagnoses.id = ?",
            (diagnosis_id,),
        ).fetchone()
        if diagnosis is None:
            raise InvalidInputError(f"no such diagnosis: {diagnosis_id}")
        if str(diagnosis["status"]) not in ("suspected", "confirmed"):
            raise InvalidInputError(
                f"diagnosis {diagnosis_id} is {diagnosis['status']}; no clearance owed"
            )
        if tested_on.isoformat() < str(diagnosis["diagnosed_on"]):
            raise InvalidInputError(
                f"tested_on {tested_on} is before diagnosis {diagnosis['diagnosed_on']}"
            )
        recorder = require_active_person(
            conn, recorded_by_slug, roles=RECORDER_ROLES, label="recorder"
        )
        if lab_result_id is not None:
            lab = conn.execute(
                "SELECT patient_id FROM lab_results WHERE id = ?", (lab_result_id,)
            ).fetchone()
            if lab is None:
                raise InvalidInputError(f"no such lab result: {lab_result_id}")
            if int(lab["patient_id"]) != int(diagnosis["patient_id"]):
                raise InvalidInputError(f"lab result {lab_result_id} is another patient's")
        test_id = insert_row(
            conn,
            "clearance_tests",
            {
                "diagnosis_id": diagnosis_id,
                "tested_on": tested_on.isoformat(),
                "result": result,
                "lab_result_id": lab_result_id,
                "recorded_by_id": int(recorder["id"]),
                "created_at": stamp_now(now),
            },
        )
        store.audit(
            actor,
            f"clearance:{result}",
            "patient",
            str(diagnosis["patient_code"]),
            f"diagnosis {diagnosis_id}",
            now,
        )
    return fetch_record(
        store.connection,
        ClearanceTest,
        f"{_SELECT} WHERE clearance_tests.id = ?",
        (test_id,),
        label="clearance test",
        key=test_id,
    )


def list_clearance_tests(store: Store, diagnosis_id: int) -> list[ClearanceTest]:
    return list_records(
        store.connection,
        ClearanceTest,
        f"{_SELECT} WHERE clearance_tests.diagnosis_id = ?"
        " ORDER BY clearance_tests.tested_on, clearance_tests.id",
        (diagnosis_id,),
    )


def consecutive_negatives(store: Store, diagnosis_id: int) -> int:
    """Negatives since the last positive, derived from ordered history."""
    rows = store.connection.execute(
        "SELECT result FROM clearance_tests WHERE diagnosis_id = ?"
        " ORDER BY tested_on DESC, id DESC",
        (diagnosis_id,),
    ).fetchall()
    count = 0
    for row in rows:
        if str(row["result"]) != "negative":
            break
        count += 1
    return count
