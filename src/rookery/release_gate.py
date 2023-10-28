"""Sign-off and the release gate.

A passed assessment is not enough on its own: a second active vet,
distinct from the assessor, must sign it off, and the signature only
clears release inside the assessment's validity window. The patient
state machine consults ``require_release_clearance`` inside its write
transaction, so a release can never slip past an expired, failed, or
unsigned assessment.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

from rookery.errors import ConflictError, NotFoundError, PermissionRuleError, StateTransitionError
from rookery.people import require_active_person
from rookery.release_assessments import ReleaseAssessment, get_release_assessment
from rookery.store import Store
from rookery.validation import format_timestamp, require_actor


def sign_off_assessment(
    store: Store,
    *,
    actor: str,
    assessment_id: int,
    signer_slug: str,
    now: datetime | None = None,
) -> ReleaseAssessment:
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
