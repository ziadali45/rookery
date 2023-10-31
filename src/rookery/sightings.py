"""Post-release sightings: append-only evidence a release worked.

A sighting is only meaningful for a released patient, and only after
the release itself. Rows are never edited; a corrected observation is
a new sighting, so the follow-up history stays honest.
"""

from __future__ import annotations

from dataclasses import dataclass

from rookery.patients import require_patient_id
from rookery.records import DictRecord, row_record
from rookery.store import Store
from rookery.validation import require_choice

SIGHTING_CONDITIONS = ("thriving", "stable", "struggling", "injured", "dead")


@dataclass(frozen=True)
class Sighting(DictRecord):
    id: int
    patient_code: str
    site_slug: str | None
    seen_at: str
    observer: str
    condition: str
    notes: str
    created_at: str


_SELECT = (
    "SELECT sightings.*, patients.code AS patient_code,"
    " release_sites.slug AS site_slug FROM sightings"
    " JOIN patients ON patients.id = sightings.patient_id"
    " LEFT JOIN release_sites ON release_sites.id = sightings.site_id"
)


def list_sightings(
    store: Store, patient_code: str, *, condition: str | None = None
) -> list[Sighting]:
    require_patient_id(store, patient_code)
    if condition is not None:
        require_choice(condition, SIGHTING_CONDITIONS, field="condition")
    rows = store.connection.execute(
        f"{_SELECT} WHERE patients.code = ? AND (? IS NULL OR sightings.condition = ?)"
        " ORDER BY sightings.seen_at, sightings.id",
        (patient_code, condition, condition),
    ).fetchall()
    return [row_record(Sighting, row) for row in rows]
