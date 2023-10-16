"""Release sites: places assessed as suitable for letting animals go.

A site records the habitat it offers and, optionally, exact coordinates
in integer microdegrees (never floats, so a stored position round-trips
exactly). Sites are retired rather than deleted: past assessments and
sightings keep pointing at the place they named.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from rookery.errors import ConflictError, InvalidInputError, NotFoundError, StateTransitionError
from rookery.records import DictRecord, row_record
from rookery.species import HABITATS
from rookery.store import Store
from rookery.validation import (
    format_timestamp,
    require_actor,
    require_choice,
    require_name,
    slugify,
)

SITE_STATUSES = ("active", "retired")
MAX_LATITUDE_MICRODEG = 90_000_000
MAX_LONGITUDE_MICRODEG = 180_000_000


@dataclass(frozen=True)
class ReleaseSite(DictRecord):
    id: int
    slug: str
    name: str
    habitat: str
    latitude_microdeg: int | None
    longitude_microdeg: int | None
    suitability_notes: str
    status: str
    created_at: str
    updated_at: str


def _require_coordinates(latitude: int | None, longitude: int | None) -> None:
    if (latitude is None) != (longitude is None):
        raise InvalidInputError("latitude and longitude must be given together or not at all")
    if latitude is not None and not -MAX_LATITUDE_MICRODEG <= latitude <= MAX_LATITUDE_MICRODEG:
        raise InvalidInputError(f"latitude_microdeg out of range: {latitude}")
    if longitude is not None and not -MAX_LONGITUDE_MICRODEG <= longitude <= MAX_LONGITUDE_MICRODEG:
        raise InvalidInputError(f"longitude_microdeg out of range: {longitude}")


def create_release_site(
    store: Store,
    *,
    actor: str,
    name: str,
    habitat: str,
    latitude_microdeg: int | None = None,
    longitude_microdeg: int | None = None,
    suitability_notes: str = "",
    now: datetime | None = None,
) -> ReleaseSite:
    actor = require_actor(actor)
    name = require_name(name)
    require_choice(habitat, HABITATS, field="habitat")
    _require_coordinates(latitude_microdeg, longitude_microdeg)
    slug = slugify(name)
    stamp = format_timestamp(now if now is not None else datetime.now(timezone.utc))
    with store.transaction() as conn:
        existing = conn.execute("SELECT id FROM release_sites WHERE slug = ?", (slug,)).fetchone()
        if existing is not None:
            raise ConflictError(f"release site already exists: {slug}")
        conn.execute(
            "INSERT INTO release_sites"
            " (slug, name, habitat, latitude_microdeg, longitude_microdeg,"
            "  suitability_notes, status, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?, ?, 'active', ?, ?)",
            (
                slug,
                name,
                habitat,
                latitude_microdeg,
                longitude_microdeg,
                suitability_notes.strip(),
                stamp,
                stamp,
            ),
        )
        store.audit(actor=actor, action="create", entity="release_site", entity_id=slug, now=now)
    return get_release_site(store, slug)


def get_release_site(store: Store, slug: str) -> ReleaseSite:
    row = store.connection.execute("SELECT * FROM release_sites WHERE slug = ?", (slug,)).fetchone()
    if row is None:
        raise NotFoundError(f"no such release site: {slug}")
    return row_record(ReleaseSite, row)


def list_release_sites(
    store: Store, *, habitat: str | None = None, status: str | None = None
) -> list[ReleaseSite]:
    if habitat is not None:
        require_choice(habitat, HABITATS, field="habitat")
    if status is not None:
        require_choice(status, SITE_STATUSES, field="status")
    rows = store.connection.execute(
        "SELECT * FROM release_sites"
        " WHERE (? IS NULL OR habitat = ?) AND (? IS NULL OR status = ?)"
        " ORDER BY name, id",
        (habitat, habitat, status, status),
    ).fetchall()
    return [row_record(ReleaseSite, row) for row in rows]


def retire_release_site(
    store: Store, *, actor: str, slug: str, now: datetime | None = None
) -> ReleaseSite:
    actor = require_actor(actor)
    stamp = format_timestamp(now if now is not None else datetime.now(timezone.utc))
    with store.transaction() as conn:
        row = conn.execute("SELECT status FROM release_sites WHERE slug = ?", (slug,)).fetchone()
        if row is None:
            raise NotFoundError(f"no such release site: {slug}")
        if str(row["status"]) == "retired":
            raise StateTransitionError(f"release site is already retired: {slug}")
        conn.execute(
            "UPDATE release_sites SET status = 'retired', updated_at = ? WHERE slug = ?",
            (stamp, slug),
        )
        store.audit(actor=actor, action="retire", entity="release_site", entity_id=slug, now=now)
    return get_release_site(store, slug)
