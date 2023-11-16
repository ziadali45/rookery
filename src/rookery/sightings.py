"""Post-release sightings: append-only evidence a release worked.

A sighting is only meaningful for a released patient, and only after
the release itself. Rows are never edited; a corrected observation is
a new sighting, so the follow-up history stays honest.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from rookery.errors import InvalidInputError, NotFoundError, StateTransitionError
from rookery.patients import require_patient_id
from rookery.records import DictRecord, row_record
from rookery.store import Store
from rookery.validation import (
    format_timestamp,
    parse_timestamp,
    require_actor,
    require_choice,
    require_name,
)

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


def record_sighting(
    store: Store,
    *,
    actor: str,
    patient_code: str,
    seen_at: datetime,
    observer: str,
    condition: str,
    site_slug: str | None = None,
    notes: str = "",
    now: datetime | None = None,
) -> Sighting:
    actor = require_actor(actor)
    observer = require_name(observer, field="observer")
    require_choice(condition, SIGHTING_CONDITIONS, field="condition")
    seen_stamp = format_timestamp(seen_at)
    moment = now if now is not None else datetime.now(timezone.utc)
    if seen_at > moment:
        raise InvalidInputError(f"seen_at is in the future: {seen_stamp}")
    stamp = format_timestamp(moment)
    with store.transaction() as conn:
        patient = conn.execute(
            "SELECT id, status, closed_at FROM patients WHERE code = ?", (patient_code,)
        ).fetchone()
        if patient is None:
            raise NotFoundError(f"no such patient: {patient_code}")
        if str(patient["status"]) != "released":
            raise StateTransitionError(
                f"patient {patient_code} is {patient['status']}; sightings follow release"
            )
        released_at = parse_timestamp(str(patient["closed_at"]), field="closed_at")
        if seen_at < released_at:
            raise InvalidInputError(
                f"seen_at {seen_stamp} is before release {patient['closed_at']}"
            )
        site_id: int | None = None
        if site_slug is not None:
            site = conn.execute(
                "SELECT id FROM release_sites WHERE slug = ?", (site_slug,)
            ).fetchone()
            if site is None:
                raise NotFoundError(f"no such release site: {site_slug}")
            site_id = int(site["id"])
        cursor = conn.execute(
            "INSERT INTO sightings"
            " (patient_id, site_id, seen_at, observer, condition, notes, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (int(patient["id"]), site_id, seen_stamp, observer, condition, notes.strip(), stamp),
        )
        sighting_id = int(cursor.lastrowid or 0)
        store.audit(
            actor=actor,
            action="sighting",
            entity="patient",
            entity_id=patient_code,
            detail=f"{condition} at {seen_stamp} by {observer}",
            now=now,
        )
    row = store.connection.execute(f"{_SELECT} WHERE sightings.id = ?", (sighting_id,)).fetchone()
    return row_record(Sighting, row)
