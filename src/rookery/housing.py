"""Housing rules: who may share an enclosure with whom.

Every assignment is re-read and re-checked inside the write transaction
(``BEGIN IMMEDIATE``), so two operators racing for the last capacity
cannot both win. The rules, in order:

- terminal patients (released, deceased, transferred) are never housed;
- quarantined patients only in quarantine enclosures, and
  non-quarantined patients only in available enclosures — maintenance
  and closed enclosures accept nobody;
- habitat must match the species;
- a solitary species is housed alone, in both directions;
- predators never share with prey, and different predator species never
  share with each other (conspecific predators may);
- total occupied capacity units plus the candidate must fit.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone

from rookery.errors import ConflictError, NotFoundError, StateTransitionError
from rookery.species import PREDATOR_DIETS, SIZE_CLASS_UNITS
from rookery.store import Store
from rookery.validation import format_timestamp, require_actor

TERMINAL = ("released", "deceased", "transferred")


@dataclass(frozen=True)
class HousingState:
    patient_code: str
    enclosure_slug: str | None
    quarantined: bool

    def to_dict(self) -> dict[str, object]:
        return {
            "patient_code": self.patient_code,
            "enclosure_slug": self.enclosure_slug,
            "quarantined": self.quarantined,
        }


def validate_housing(
    conn: sqlite3.Connection,
    *,
    patient_code: str,
    species_slug: str,
    diet_class: str,
    habitat: str,
    size_class: str,
    solitary: bool,
    quarantined: bool,
    enclosure_slug: str,
) -> int:
    """Check every housing rule for one candidate; return enclosure id.

    Callers run this inside their write transaction so the occupant set
    read here is the set the write commits against.
    """
    enclosure = conn.execute(
        "SELECT id, habitat, capacity_units, status FROM enclosures WHERE slug = ?",
        (enclosure_slug,),
    ).fetchone()
    if enclosure is None:
        raise NotFoundError(f"no such enclosure: {enclosure_slug}")
    status = str(enclosure["status"])
    if quarantined and status != "quarantine":
        raise ConflictError(
            f"patient {patient_code} is quarantined and needs a quarantine "
            f"enclosure; {enclosure_slug} is {status}"
        )
    if not quarantined and status != "available":
        raise ConflictError(f"enclosure {enclosure_slug} is {status}, not available")
    if str(enclosure["habitat"]) != habitat:
        raise ConflictError(
            f"enclosure {enclosure_slug} is {enclosure['habitat']} habitat, "
            f"species {species_slug} needs {habitat}"
        )
    occupants = conn.execute(
        "SELECT species.slug AS species_slug, species.diet_class AS diet_class,"
        " species.solitary AS solitary, species.size_class AS size_class,"
        " COUNT(*) AS total"
        " FROM patients JOIN species ON species.id = patients.species_id"
        " WHERE patients.enclosure_id = ?"
        " AND patients.status NOT IN (?, ?, ?)"
        " AND patients.code != ?"
        " GROUP BY species.slug, species.diet_class, species.solitary, species.size_class",
        (int(enclosure["id"]), *TERMINAL, patient_code),
    ).fetchall()
    if occupants and solitary:
        raise ConflictError(
            f"species {species_slug} is solitary and cannot share enclosure {enclosure_slug}"
        )
    candidate_is_predator = diet_class in PREDATOR_DIETS
    occupied_units = 0
    for occupant in occupants:
        if bool(occupant["solitary"]):
            raise ConflictError(
                f"enclosure {enclosure_slug} holds a solitary {occupant['species_slug']}"
            )
        occupant_is_predator = str(occupant["diet_class"]) in PREDATOR_DIETS
        if candidate_is_predator != occupant_is_predator:
            raise ConflictError(
                f"predators and prey cannot share enclosure {enclosure_slug} "
                f"({species_slug} with {occupant['species_slug']})"
            )
        if candidate_is_predator and str(occupant["species_slug"]) != species_slug:
            raise ConflictError(
                f"different predator species cannot share enclosure {enclosure_slug} "
                f"({species_slug} with {occupant['species_slug']})"
            )
        occupied_units += SIZE_CLASS_UNITS[str(occupant["size_class"])] * int(occupant["total"])
    candidate_units = SIZE_CLASS_UNITS[size_class]
    capacity = int(enclosure["capacity_units"])
    if occupied_units + candidate_units > capacity:
        raise ConflictError(
            f"enclosure {enclosure_slug} has {capacity - occupied_units} of "
            f"{capacity} units free; patient {patient_code} needs {candidate_units}"
        )
    return int(enclosure["id"])


def _patient_row(conn: sqlite3.Connection, code: str) -> sqlite3.Row:
    row: sqlite3.Row | None = conn.execute(
        "SELECT patients.code, patients.status, patients.quarantined,"
        " patients.enclosure_id, species.slug AS species_slug,"
        " species.diet_class, species.habitat, species.size_class, species.solitary,"
        " enclosures.slug AS enclosure_slug"
        " FROM patients"
        " JOIN species ON species.id = patients.species_id"
        " LEFT JOIN enclosures ON enclosures.id = patients.enclosure_id"
        " WHERE patients.code = ?",
        (code,),
    ).fetchone()
    if row is None:
        raise NotFoundError(f"no such patient: {code}")
    return row


def _require_housable(row: sqlite3.Row, code: str) -> None:
    if str(row["status"]) in TERMINAL:
        raise StateTransitionError(f"patient {code} is {row['status']} and cannot be housed")


def _state(row: sqlite3.Row, enclosure_slug: str | None) -> HousingState:
    return HousingState(
        patient_code=str(row["code"]),
        enclosure_slug=enclosure_slug,
        quarantined=bool(row["quarantined"]),
    )


def _assign(
    store: Store,
    *,
    actor: str,
    code: str,
    enclosure_slug: str,
    action: str,
    now: datetime | None,
) -> HousingState:
    actor = require_actor(actor)
    stamp = format_timestamp(now if now is not None else datetime.now(timezone.utc))
    with store.transaction() as conn:
        row = _patient_row(conn, code)
        _require_housable(row, code)
        current_slug = row["enclosure_slug"]
        if action == "house" and current_slug is not None:
            raise ConflictError(f"patient {code} is already housed in {current_slug}; use move")
        if action == "move" and current_slug is None:
            raise ConflictError(f"patient {code} is not housed; use house")
        if action == "move" and str(current_slug) == enclosure_slug:
            raise ConflictError(f"patient {code} is already in {enclosure_slug}")
        enclosure_id = validate_housing(
            conn,
            patient_code=code,
            species_slug=str(row["species_slug"]),
            diet_class=str(row["diet_class"]),
            habitat=str(row["habitat"]),
            size_class=str(row["size_class"]),
            solitary=bool(row["solitary"]),
            quarantined=bool(row["quarantined"]),
            enclosure_slug=enclosure_slug,
        )
        conn.execute(
            "UPDATE patients SET enclosure_id = ?, updated_at = ? WHERE code = ?",
            (enclosure_id, stamp, code),
        )
        detail = enclosure_slug if current_slug is None else f"{current_slug} -> {enclosure_slug}"
        store.audit(
            actor=actor, action=action, entity="patient", entity_id=code, detail=detail, now=now
        )
        return _state(row, enclosure_slug)


def house_patient(
    store: Store,
    *,
    actor: str,
    code: str,
    enclosure_slug: str,
    now: datetime | None = None,
) -> HousingState:
    """House an unhoused patient, enforcing every housing rule."""
    return _assign(
        store, actor=actor, code=code, enclosure_slug=enclosure_slug, action="house", now=now
    )


def move_patient(
    store: Store,
    *,
    actor: str,
    code: str,
    enclosure_slug: str,
    now: datetime | None = None,
) -> HousingState:
    """Move a housed patient to a different enclosure."""
    return _assign(
        store, actor=actor, code=code, enclosure_slug=enclosure_slug, action="move", now=now
    )


def unhouse_patient(
    store: Store, *, actor: str, code: str, now: datetime | None = None
) -> HousingState:
    actor = require_actor(actor)
    stamp = format_timestamp(now if now is not None else datetime.now(timezone.utc))
    with store.transaction() as conn:
        row = _patient_row(conn, code)
        if row["enclosure_slug"] is None:
            raise ConflictError(f"patient {code} is not housed")
        conn.execute(
            "UPDATE patients SET enclosure_id = NULL, updated_at = ? WHERE code = ?",
            (stamp, code),
        )
        store.audit(
            actor=actor,
            action="unhouse",
            entity="patient",
            entity_id=code,
            detail=str(row["enclosure_slug"]),
            now=now,
        )
        return _state(row, None)


def set_quarantine(
    store: Store,
    *,
    actor: str,
    code: str,
    quarantined: bool,
    now: datetime | None = None,
) -> HousingState:
    """Flag or clear quarantine, refusing a mismatch with current housing."""
    actor = require_actor(actor)
    stamp = format_timestamp(now if now is not None else datetime.now(timezone.utc))
    with store.transaction() as conn:
        row = _patient_row(conn, code)
        _require_housable(row, code)
        if bool(row["quarantined"]) == quarantined:
            state = "quarantined" if quarantined else "not quarantined"
            raise StateTransitionError(f"patient {code} is already {state}")
        if row["enclosure_id"] is not None:
            enclosure = conn.execute(
                "SELECT slug, status FROM enclosures WHERE id = ?",
                (int(row["enclosure_id"]),),
            ).fetchone()
            required = "quarantine" if quarantined else "available"
            if enclosure is not None and str(enclosure["status"]) != required:
                raise ConflictError(
                    f"patient {code} is housed in {enclosure['slug']} "
                    f"({enclosure['status']}); move or unhouse before changing quarantine"
                )
        conn.execute(
            "UPDATE patients SET quarantined = ?, updated_at = ? WHERE code = ?",
            (int(quarantined), stamp, code),
        )
        store.audit(
            actor=actor,
            action="quarantine:on" if quarantined else "quarantine:off",
            entity="patient",
            entity_id=code,
            now=now,
        )
        slug = row["enclosure_slug"]
        return HousingState(
            patient_code=code,
            enclosure_slug=str(slug) if slug is not None else None,
            quarantined=quarantined,
        )
