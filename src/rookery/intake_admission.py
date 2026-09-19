"""Converting a finder report into a patient admission.

Conversion is one transaction: the patient is admitted with the
report's location, age class, and condition as admission cause, and
the report closes as admitted pointing at that patient. A report
with no known species cannot convert until someone names the species
explicitly; the guess text alone never invents a species record.
"""

from __future__ import annotations

from datetime import datetime

from rookery.errors import InvalidInputError
from rookery.intake import get_intake_report, require_open_intake
from rookery.patients import Patient, admit_patient
from rookery.store import Store
from rookery.validation import require_actor, stamp_now

_CAUSE_BY_CONDITION = {
    "injured": "injured",
    "orphaned": "orphaned",
    "sick": "sick",
    "entangled": "entangled",
    "healthy": "other",
    "other": "other",
}


def admit_from_intake(
    store: Store,
    *,
    actor: str,
    code: str,
    patient_code: str,
    patient_name: str,
    species_slug: str | None = None,
    enclosure_slug: str | None = None,
    weight_g: int | None = None,
    quarantined: bool = False,
    now: datetime | None = None,
) -> Patient:
    actor = require_actor(actor)
    stamp = stamp_now(now)
    with store.transaction() as conn:
        row = require_open_intake(conn, code)
        resolved_species = species_slug or (
            str(row["species_slug"]) if row["species_slug"] is not None else None
        )
        if resolved_species is None:
            raise InvalidInputError(f"intake report {code} has no known species; name one to admit")
        patient = admit_patient(
            store,
            actor=actor,
            code=patient_code,
            species_slug=resolved_species,
            name=patient_name,
            age_class=str(row["age_class"]),
            admission_cause=_CAUSE_BY_CONDITION[str(row["condition"])],
            weight_g=weight_g,
            found_location=str(row["found_location"]),
            condition_notes=str(row["circumstances"]),
            quarantined=quarantined,
            enclosure_slug=enclosure_slug,
            now=now,
        )
        conn.execute(
            "UPDATE intake_reports SET status = 'admitted', outcome = 'admitted',"
            " patient_id = (SELECT id FROM patients WHERE code = ?),"
            " closed_at = ?, updated_at = ? WHERE code = ?",
            (patient_code, stamp, stamp, code),
        )
        store.audit(
            actor=actor,
            action="admit-from-intake",
            entity="intake",
            entity_id=code,
            detail=f"patient={patient_code}",
            now=now,
        )
    return patient


def intake_patient_code(store: Store, code: str) -> str | None:
    """Patient a report converted into, if it has converted."""
    return get_intake_report(store, code).patient_code
