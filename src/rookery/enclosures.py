"""Enclosures: the physical spaces patients are housed in.

An enclosure has a habitat type and a capacity measured in the same
units a species' size class occupies (see ``SIZE_CLASS_UNITS``), so
housing rules can compare a patient against a space without either side
knowing the other's internals. Status is explicit: an enclosure under
maintenance, in quarantine use, or closed must never silently accept a
new patient.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone

from rookery.errors import ConflictError, NotFoundError, StateTransitionError
from rookery.species import HABITATS, SIZE_CLASS_UNITS, Species
from rookery.store import Store
from rookery.validation import (
    format_timestamp,
    require_actor,
    require_choice,
    require_name,
    require_positive_int,
    slugify,
)

ENCLOSURE_STATUSES = ("available", "maintenance", "quarantine", "closed")

_ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    "available": frozenset({"maintenance", "quarantine", "closed"}),
    "maintenance": frozenset({"available", "closed"}),
    "quarantine": frozenset({"available", "maintenance", "closed"}),
    "closed": frozenset({"maintenance"}),
}


@dataclass(frozen=True)
class Enclosure:
    id: int
    slug: str
    name: str
    habitat: str
    capacity_units: int
    status: str
    location: str
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "slug": self.slug,
            "name": self.name,
            "habitat": self.habitat,
            "capacity_units": self.capacity_units,
            "status": self.status,
            "location": self.location,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    def fits_species(self, species: Species) -> bool:
        """Whether one patient of this species could be housed here now.

        Habitat must match, the enclosure must be available, and one
        patient must fit inside the total capacity. Occupancy by other
        patients is a housing-rule concern layered on top of this.
        """
        if self.status != "available":
            return False
        if self.habitat != species.habitat:
            return False
        return SIZE_CLASS_UNITS[species.size_class] <= self.capacity_units


def _from_row(row: sqlite3.Row) -> Enclosure:
    return Enclosure(
        id=int(row["id"]),
        slug=str(row["slug"]),
        name=str(row["name"]),
        habitat=str(row["habitat"]),
        capacity_units=int(row["capacity_units"]),
        status=str(row["status"]),
        location=str(row["location"]),
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
    )


def create_enclosure(
    store: Store,
    *,
    actor: str,
    name: str,
    habitat: str,
    capacity_units: int,
    location: str = "",
    now: datetime | None = None,
) -> Enclosure:
    actor = require_actor(actor)
    name = require_name(name)
    require_choice(habitat, HABITATS, field="habitat")
    require_positive_int(capacity_units, field="capacity_units")
    slug = slugify(name)
    moment = format_timestamp(now if now is not None else datetime.now(timezone.utc))
    with store.transaction() as conn:
        existing = conn.execute("SELECT id FROM enclosures WHERE slug = ?", (slug,)).fetchone()
        if existing is not None:
            raise ConflictError(f"enclosure already exists: {slug}")
        conn.execute(
            "INSERT INTO enclosures"
            " (slug, name, habitat, capacity_units, status, location, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, 'available', ?, ?, ?)",
            (slug, name, habitat, capacity_units, location.strip(), moment, moment),
        )
        store.audit(actor=actor, action="create", entity="enclosure", entity_id=slug, now=now)
    return get_enclosure(store, slug)


def get_enclosure(store: Store, slug: str) -> Enclosure:
    row = store.connection.execute("SELECT * FROM enclosures WHERE slug = ?", (slug,)).fetchone()
    if row is None:
        raise NotFoundError(f"no such enclosure: {slug}")
    return _from_row(row)


def list_enclosures(
    store: Store, *, habitat: str | None = None, status: str | None = None
) -> list[Enclosure]:
    if habitat is not None:
        require_choice(habitat, HABITATS, field="habitat")
    if status is not None:
        require_choice(status, ENCLOSURE_STATUSES, field="status")
    rows = store.connection.execute(
        "SELECT * FROM enclosures"
        " WHERE (? IS NULL OR habitat = ?)"
        " AND (? IS NULL OR status = ?)"
        " ORDER BY name, id",
        (habitat, habitat, status, status),
    ).fetchall()
    return [_from_row(row) for row in rows]


def change_enclosure_status(
    store: Store, *, actor: str, slug: str, new_status: str, now: datetime | None = None
) -> Enclosure:
    actor = require_actor(actor)
    require_choice(new_status, ENCLOSURE_STATUSES, field="status")
    moment = format_timestamp(now if now is not None else datetime.now(timezone.utc))
    with store.transaction() as conn:
        row = conn.execute("SELECT id, status FROM enclosures WHERE slug = ?", (slug,)).fetchone()
        if row is None:
            raise NotFoundError(f"no such enclosure: {slug}")
        current = str(row["status"])
        if new_status == current:
            raise StateTransitionError(f"enclosure {slug} is already {new_status}")
        if new_status not in _ALLOWED_TRANSITIONS[current]:
            raise StateTransitionError(
                f"enclosure {slug} cannot move from {current} to {new_status}"
            )
        occupants = conn.execute(
            "SELECT quarantined, COUNT(*) AS total FROM patients"
            " WHERE enclosure_id = ?"
            " AND status NOT IN ('released', 'deceased', 'transferred')"
            " GROUP BY quarantined",
            (int(row["id"]),),
        ).fetchall()
        housed = sum(int(occupant["total"]) for occupant in occupants)
        quarantined_housed = sum(
            int(occupant["total"]) for occupant in occupants if bool(occupant["quarantined"])
        )
        if housed and new_status in ("maintenance", "closed"):
            raise ConflictError(
                f"enclosure {slug} still houses {housed} patient(s); "
                f"move or unhouse them before {new_status}"
            )
        if new_status == "quarantine" and housed > quarantined_housed:
            raise ConflictError(
                f"enclosure {slug} houses non-quarantined patients; "
                "it cannot become a quarantine enclosure around them"
            )
        if new_status == "available" and quarantined_housed:
            raise ConflictError(
                f"enclosure {slug} houses quarantined patients; "
                "it cannot become available around them"
            )
        conn.execute(
            "UPDATE enclosures SET status = ?, updated_at = ? WHERE slug = ?",
            (new_status, moment, slug),
        )
        store.audit(
            actor=actor,
            action=f"status:{new_status}",
            entity="enclosure",
            entity_id=slug,
            detail=f"{current} -> {new_status}",
            now=now,
        )
    return get_enclosure(store, slug)
