"""Release assessments: the checklist that gates letting a patient go.

Only a patient in ``ready-for-release`` may be assessed, and only by an
active vet. Three criteria are judged by the assessor with evidence
(mobility, independent feeding, predator awareness); three are derived
from records the centre already holds (weight against the species
minimum, habitat match with the chosen site, quarantine cleared), so an
operator can never simply assert them. The overall result is derived:
any ``fail`` fails the assessment. A passed assessment must be signed
off by a second vet and stays valid for fourteen days.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from rookery.errors import (
    ConflictError,
    InvalidInputError,
    NotFoundError,
    PermissionRuleError,
    StateTransitionError,
)
from rookery.patients import require_patient_id
from rookery.people import require_active_person
from rookery.records import DictRecord
from rookery.release_criteria import (
    ASSESSMENT_VALID_DAYS,
    CriterionInput,
    ReleaseCriterion,
    derive_overall,
    derived_criteria,
    validate_manual_criteria,
)
from rookery.store import Store
from rookery.validation import format_timestamp, require_actor
from rookery.weights import weight_summary


@dataclass(frozen=True)
class ReleaseAssessment(DictRecord):
    id: int
    patient_code: str
    assessor_slug: str
    site_slug: str | None
    assessed_on: str
    expires_on: str
    overall: str
    notes: str
    signed_by_slug: str | None
    signed_at: str | None
    criteria: tuple[ReleaseCriterion, ...]
    created_at: str
    updated_at: str


_SELECT = (
    "SELECT release_assessments.*, patients.code AS patient_code,"
    " assessor.slug AS assessor_slug, release_sites.slug AS site_slug,"
    " signer.slug AS signed_by_slug FROM release_assessments"
    " JOIN patients ON patients.id = release_assessments.patient_id"
    " JOIN people assessor ON assessor.id = release_assessments.assessor_id"
    " LEFT JOIN release_sites ON release_sites.id = release_assessments.site_id"
    " LEFT JOIN people signer ON signer.id = release_assessments.signed_by_id"
)


def _with_criteria(store: Store, rows: list[sqlite3.Row]) -> list[ReleaseAssessment]:
    # One batched criteria query for every assessment, never one per row.
    if not rows:
        return []
    ids = [int(row["id"]) for row in rows]
    criteria_rows = store.connection.execute(
        "SELECT assessment_id, criterion, result, evidence FROM release_criteria"
        " WHERE assessment_id IN (SELECT value FROM json_each(?))"
        " ORDER BY assessment_id, id",
        (json.dumps(ids),),
    ).fetchall()
    by_assessment: dict[int, list[ReleaseCriterion]] = {identifier: [] for identifier in ids}
    for row in criteria_rows:
        by_assessment[int(row["assessment_id"])].append(
            ReleaseCriterion(str(row["criterion"]), str(row["result"]), str(row["evidence"]))
        )
    return [
        ReleaseAssessment(
            id=int(row["id"]),
            patient_code=str(row["patient_code"]),
            assessor_slug=str(row["assessor_slug"]),
            site_slug=str(row["site_slug"]) if row["site_slug"] is not None else None,
            assessed_on=str(row["assessed_on"]),
            expires_on=str(row["expires_on"]),
            overall=str(row["overall"]),
            notes=str(row["notes"]),
            signed_by_slug=str(row["signed_by_slug"]) if row["signed_by_slug"] else None,
            signed_at=str(row["signed_at"]) if row["signed_at"] is not None else None,
            criteria=tuple(by_assessment[int(row["id"])]),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
        )
        for row in rows
    ]


def get_release_assessment(store: Store, assessment_id: int) -> ReleaseAssessment:
    row = store.connection.execute(
        f"{_SELECT} WHERE release_assessments.id = ?", (assessment_id,)
    ).fetchone()
    if row is None:
        raise NotFoundError(f"no such release assessment: {assessment_id}")
    return _with_criteria(store, [row])[0]


def list_release_assessments(store: Store, patient_code: str) -> list[ReleaseAssessment]:
    require_patient_id(store, patient_code)
    rows = store.connection.execute(
        f"{_SELECT} WHERE patients.code = ?"
        " ORDER BY release_assessments.assessed_on, release_assessments.id",
        (patient_code,),
    ).fetchall()
    return _with_criteria(store, list(rows))


def assess_release(
    store: Store,
    *,
    actor: str,
    patient_code: str,
    assessor_slug: str,
    assessed_on: date,
    criteria: tuple[CriterionInput, ...],
    site_slug: str | None = None,
    notes: str = "",
    now: datetime | None = None,
) -> ReleaseAssessment:
    actor = require_actor(actor)
    manual = validate_manual_criteria(criteria)
    moment = now if now is not None else datetime.now(timezone.utc)
    if assessed_on > moment.date():
        raise InvalidInputError(f"assessed_on is in the future: {assessed_on}")
    stamp = format_timestamp(moment)
    expires_on = assessed_on + timedelta(days=ASSESSMENT_VALID_DAYS)
    with store.transaction() as conn:
        patient = conn.execute(
            "SELECT patients.id, patients.status, patients.quarantined,"
            " species.habitat AS species_habitat FROM patients"
            " JOIN species ON species.id = patients.species_id WHERE patients.code = ?",
            (patient_code,),
        ).fetchone()
        if patient is None:
            raise NotFoundError(f"no such patient: {patient_code}")
        if str(patient["status"]) != "ready-for-release":
            raise StateTransitionError(
                f"patient {patient_code} is {patient['status']};"
                " only ready-for-release patients are assessed"
            )
        assessor = require_active_person(
            conn, assessor_slug, roles=frozenset({"vet"}), label="assessor"
        )
        site_id: int | None = None
        site_habitat: str | None = None
        if site_slug is not None:
            site = conn.execute(
                "SELECT id, habitat, status FROM release_sites WHERE slug = ?", (site_slug,)
            ).fetchone()
            if site is None:
                raise NotFoundError(f"no such release site: {site_slug}")
            if str(site["status"]) != "active":
                raise ConflictError(f"release site is retired: {site_slug}")
            site_id, site_habitat = int(site["id"]), str(site["habitat"])
        summary = weight_summary(store, patient_code)
        derived = derived_criteria(
            weight_status=summary.release_weight_status,
            current_weight_g=summary.current_weight_g,
            release_min_weight_g=summary.release_min_weight_g,
            species_habitat=str(patient["species_habitat"]),
            site_habitat=site_habitat,
            quarantined=bool(patient["quarantined"]),
        )
        all_criteria = derived + tuple(
            ReleaseCriterion(item.criterion, item.result, item.evidence) for item in manual
        )
        overall = derive_overall(all_criteria)
        cursor = conn.execute(
            "INSERT INTO release_assessments"
            " (patient_id, assessor_id, site_id, assessed_on, expires_on, overall,"
            "  notes, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                int(patient["id"]),
                int(assessor["id"]),
                site_id,
                assessed_on.isoformat(),
                expires_on.isoformat(),
                overall,
                notes.strip(),
                stamp,
                stamp,
            ),
        )
        assessment_id = int(cursor.lastrowid or 0)
        for item in all_criteria:
            conn.execute(
                "INSERT INTO release_criteria (assessment_id, criterion, result, evidence)"
                " VALUES (?, ?, ?, ?)",
                (assessment_id, item.criterion, item.result, item.evidence),
            )
        store.audit(
            actor=actor,
            action="release-assess",
            entity="patient",
            entity_id=patient_code,
            detail=f"assessment {assessment_id} {overall} by {assessor_slug}",
            now=now,
        )
    return get_release_assessment(store, assessment_id)


def sign_off_assessment(
    store: Store,
    *,
    actor: str,
    assessment_id: int,
    signer_slug: str,
    now: datetime | None = None,
) -> ReleaseAssessment:
    """Second-vet sign-off: distinct from the assessor, inside validity."""
    actor = require_actor(actor)
    moment = now if now is not None else datetime.now(timezone.utc)
    stamp = format_timestamp(moment)
    with store.transaction() as conn:
        row = conn.execute(
            "SELECT patient_id, assessor_id, overall, expires_on, signed_by_id"
            " FROM release_assessments WHERE id = ?",
            (assessment_id,),
        ).fetchone()
        if row is None:
            raise NotFoundError(f"no such release assessment: {assessment_id}")
        if str(row["overall"]) != "passed":
            raise StateTransitionError(f"assessment {assessment_id} failed and cannot be signed")
        if row["signed_by_id"] is not None:
            raise ConflictError(f"assessment {assessment_id} is already signed off")
        if date.fromisoformat(str(row["expires_on"])) < moment.date():
            raise StateTransitionError(f"assessment {assessment_id} expired on {row['expires_on']}")
        signer = require_active_person(conn, signer_slug, roles=frozenset({"vet"}), label="signer")
        if int(signer["id"]) == int(row["assessor_id"]):
            raise PermissionRuleError("signer must be a different vet from the assessor")
        conn.execute(
            "UPDATE release_assessments SET signed_by_id = ?, signed_at = ?, updated_at = ?"
            " WHERE id = ?",
            (int(signer["id"]), stamp, stamp, assessment_id),
        )
        patient = conn.execute(
            "SELECT code FROM patients WHERE id = ?", (int(row["patient_id"]),)
        ).fetchone()
        store.audit(
            actor=actor,
            action="release-sign-off",
            entity="patient",
            entity_id=str(patient["code"]),
            detail=f"assessment {assessment_id} signed by {signer_slug}",
            now=now,
        )
    return get_release_assessment(store, assessment_id)
