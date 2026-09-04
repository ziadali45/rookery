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
from rookery.records import DictRecord
from rookery.store import Store
from rookery.validation import format_timestamp, require_actor, require_choice
from rookery.weights import weight_summary

MANUAL_CRITERIA = ("mobility", "feeding", "predator-awareness")
DERIVED_CRITERIA = ("weight", "habitat", "quarantine")
CRITERIA = DERIVED_CRITERIA + MANUAL_CRITERIA
CRITERION_RESULTS = ("pass", "fail", "na")
OVERALL_RESULTS = ("passed", "failed")
ASSESSMENT_VALID_DAYS = 14


@dataclass(frozen=True)
class CriterionInput:
    criterion: str
    result: str
    evidence: str = ""


@dataclass(frozen=True)
class ReleaseCriterion(DictRecord):
    criterion: str
    result: str
    evidence: str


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


def validate_manual_criteria(criteria: tuple[CriterionInput, ...]) -> tuple[CriterionInput, ...]:
    """Exactly the manual criteria, once each, with evidence for a fail."""
    seen: dict[str, CriterionInput] = {}
    for item in criteria:
        if item.criterion in DERIVED_CRITERIA:
            raise InvalidInputError(
                f"criterion {item.criterion} is derived from records and cannot be asserted"
            )
        require_choice(item.criterion, MANUAL_CRITERIA, field="criterion")
        require_choice(item.result, CRITERION_RESULTS, field=f"{item.criterion} result")
        if item.criterion in seen:
            raise InvalidInputError(f"criterion given twice: {item.criterion}")
        if item.result == "fail" and not item.evidence.strip():
            raise InvalidInputError(f"criterion {item.criterion} failed without evidence")
        seen[item.criterion] = CriterionInput(item.criterion, item.result, item.evidence.strip())
    missing = [name for name in MANUAL_CRITERIA if name not in seen]
    if missing:
        raise InvalidInputError(f"missing criteria: {', '.join(missing)}")
    return tuple(seen[name] for name in MANUAL_CRITERIA)


def derive_overall(criteria: tuple[ReleaseCriterion, ...]) -> str:
    """Passed only when nothing failed; ``na`` never blocks or passes alone."""
    return "failed" if any(item.result == "fail" for item in criteria) else "passed"


def derived_criteria(
    *,
    weight_status: str,
    current_weight_g: int | None,
    release_min_weight_g: int | None,
    species_habitat: str,
    site_habitat: str | None,
    quarantined: bool,
) -> tuple[ReleaseCriterion, ...]:
    """Weight, habitat, and quarantine results from existing records."""
    if weight_status == "met":
        weight = ReleaseCriterion(
            "weight", "pass", f"current {current_weight_g}g meets minimum {release_min_weight_g}g"
        )
    elif weight_status == "not-met":
        weight = ReleaseCriterion(
            "weight", "fail", f"current {current_weight_g}g below minimum {release_min_weight_g}g"
        )
    else:
        weight = ReleaseCriterion("weight", "na", "no species minimum or no recorded weight")
    if site_habitat is None:
        habitat = ReleaseCriterion("habitat", "na", "no release site chosen yet")
    elif site_habitat == species_habitat:
        habitat = ReleaseCriterion("habitat", "pass", f"site habitat {site_habitat} matches")
    else:
        habitat = ReleaseCriterion(
            "habitat", "fail", f"site habitat {site_habitat} is not {species_habitat}"
        )
    quarantine = (
        ReleaseCriterion("quarantine", "fail", "patient is still quarantined")
        if quarantined
        else ReleaseCriterion("quarantine", "pass", "not quarantined")
    )
    return weight, habitat, quarantine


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
        assessor = conn.execute(
            "SELECT id, role, status FROM people WHERE slug = ?", (assessor_slug,)
        ).fetchone()
        if assessor is None:
            raise NotFoundError(f"no such person: {assessor_slug}")
        if str(assessor["status"]) != "active" or str(assessor["role"]) != "vet":
            raise PermissionRuleError(f"assessor {assessor_slug} must be an active vet")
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
