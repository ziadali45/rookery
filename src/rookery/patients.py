"""Patients: individual animals admitted to the centre.

Admission creates a patient in ``admitted``; from there the state
machine is explicit. A patient must be stabilised before entering
general care, and may only be released from ``ready-for-release``.
``released``, ``deceased``, and ``transferred`` are terminal: the record
closes and never reopens, so history stays honest. Housing assignment
rules (who may share with whom) layer on top of the enclosure reference
kept here.
"""

from __future__ import annotations

import sqlite3
from dataclasses import asdict, dataclass
from datetime import datetime, timezone

from rookery.errors import ConflictError, NotFoundError, StateTransitionError
from rookery.housing import validate_housing
from rookery.species import get_species
from rookery.store import Store
from rookery.validation import (
    format_timestamp,
    require_actor,
    require_choice,
    require_name,
    require_positive_int,
    require_slug,
)

PATIENT_STATUSES = (
    "admitted",
    "stabilising",
    "in-care",
    "ready-for-release",
    "released",
    "deceased",
    "transferred",
)
TERMINAL_STATUSES = frozenset({"released", "deceased", "transferred"})
SEXES = ("unknown", "female", "male")
AGE_CLASSES = ("juvenile", "subadult", "adult", "unknown")

_ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    "admitted": frozenset({"stabilising", "deceased", "transferred"}),
    "stabilising": frozenset({"in-care", "deceased", "transferred"}),
    "in-care": frozenset({"stabilising", "ready-for-release", "deceased", "transferred"}),
    "ready-for-release": frozenset({"in-care", "released", "deceased", "transferred"}),
    "released": frozenset(),
    "deceased": frozenset(),
    "transferred": frozenset(),
}


@dataclass(frozen=True)
class Patient:
    id: int
    code: str
    species_slug: str
    enclosure_slug: str | None
    name: str
    status: str
    quarantined: bool
    sex: str
    age_class: str
    weight_g: int | None
    found_location: str
    condition_notes: str
    admitted_at: str
    closed_at: str | None
    created_at: str
    updated_at: str

    @property
    def is_terminal(self) -> bool:
        return self.status in TERMINAL_STATUSES

    def allowed_transitions(self) -> tuple[str, ...]:
        return tuple(sorted(_ALLOWED_TRANSITIONS[self.status]))

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


_SELECT = (
    "SELECT patients.*, species.slug AS species_slug, enclosures.slug AS enclosure_slug"
    " FROM patients"
    " JOIN species ON species.id = patients.species_id"
    " LEFT JOIN enclosures ON enclosures.id = patients.enclosure_id"
)


def _from_row(row: sqlite3.Row) -> Patient:
    return Patient(
        id=int(row["id"]),
        code=str(row["code"]),
        species_slug=str(row["species_slug"]),
        enclosure_slug=str(row["enclosure_slug"]) if row["enclosure_slug"] is not None else None,
        name=str(row["name"]),
        status=str(row["status"]),
        quarantined=bool(row["quarantined"]),
        sex=str(row["sex"]),
        age_class=str(row["age_class"]),
        weight_g=int(row["weight_g"]) if row["weight_g"] is not None else None,
        found_location=str(row["found_location"]),
        condition_notes=str(row["condition_notes"]),
        admitted_at=str(row["admitted_at"]),
        closed_at=str(row["closed_at"]) if row["closed_at"] is not None else None,
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
    )


def admit_patient(
    store: Store,
    *,
    actor: str,
    code: str,
    species_slug: str,
    name: str,
    sex: str = "unknown",
    age_class: str = "unknown",
    weight_g: int | None = None,
    found_location: str = "",
    condition_notes: str = "",
    quarantined: bool = False,
    enclosure_slug: str | None = None,
    admitted_at: datetime | None = None,
    now: datetime | None = None,
) -> Patient:
    actor = require_actor(actor)
    code = require_slug(code, field="patient code")
    name = require_name(name)
    require_choice(sex, SEXES, field="sex")
    require_choice(age_class, AGE_CLASSES, field="age_class")
    if weight_g is not None:
        require_positive_int(weight_g, field="weight_g")
    moment = now if now is not None else datetime.now(timezone.utc)
    admitted_stamp = format_timestamp(admitted_at if admitted_at is not None else moment)
    stamp = format_timestamp(moment)
    with store.transaction() as conn:
        species_row = conn.execute(
            "SELECT id, archived_at FROM species WHERE slug = ?",
            (species_slug,),
        ).fetchone()
        if species_row is None:
            raise NotFoundError(f"no such species: {species_slug}")
        if species_row["archived_at"] is not None:
            raise ConflictError(f"species is archived and cannot accept patients: {species_slug}")
        enclosure_id: int | None = None
        if enclosure_slug is not None:
            species = get_species(store, species_slug)
            enclosure_id = validate_housing(
                conn,
                patient_code=code,
                species_slug=species_slug,
                diet_class=species.diet_class,
                habitat=species.habitat,
                size_class=species.size_class,
                solitary=species.solitary,
                quarantined=quarantined,
                enclosure_slug=enclosure_slug,
            )
        existing = conn.execute("SELECT id FROM patients WHERE code = ?", (code,)).fetchone()
        if existing is not None:
            raise ConflictError(f"patient already exists: {code}")
        conn.execute(
            "INSERT INTO patients"
            " (code, species_id, enclosure_id, name, status, quarantined, sex, age_class,"
            "  weight_g, found_location, condition_notes, admitted_at, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, 'admitted', ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                int(species_row["id"]),
                enclosure_id,
                name,
                int(quarantined),
                sex,
                age_class,
                weight_g,
                found_location.strip(),
                condition_notes.strip(),
                admitted_stamp,
                stamp,
                stamp,
            ),
        )
        store.audit(
            actor=actor,
            action="admit",
            entity="patient",
            entity_id=code,
            detail=f"species={species_slug}",
            now=now,
        )
    return get_patient(store, code)


def get_patient(store: Store, code: str) -> Patient:
    row = store.connection.execute(f"{_SELECT} WHERE patients.code = ?", (code,)).fetchone()
    if row is None:
        raise NotFoundError(f"no such patient: {code}")
    return _from_row(row)


def require_patient_id(store: Store, code: str) -> int:
    """Patient id for ``code``, or a typed not-found error.

    One home for the existence check every patient-scoped listing needs,
    so the error message and code never drift between modules.
    """
    row = store.connection.execute("SELECT id FROM patients WHERE code = ?", (code,)).fetchone()
    if row is None:
        raise NotFoundError(f"no such patient: {code}")
    return int(row["id"])


def require_open_patient(conn: sqlite3.Connection, code: str) -> sqlite3.Row:
    """Patient row inside a write transaction, refusing terminal records.

    One home for the closed-record rule every clinical write shares, so
    examinations, weights, and care plans refuse identically.
    """
    row: sqlite3.Row | None = conn.execute(
        "SELECT id, status, admitted_at FROM patients WHERE code = ?", (code,)
    ).fetchone()
    if row is None:
        raise NotFoundError(f"no such patient: {code}")
    if str(row["status"]) in TERMINAL_STATUSES:
        raise StateTransitionError(f"patient {code} is {row['status']}; the record is closed")
    return row


def list_patients(
    store: Store,
    *,
    status: str | None = None,
    species_slug: str | None = None,
    enclosure_slug: str | None = None,
) -> list[Patient]:
    if status is not None:
        require_choice(status, PATIENT_STATUSES, field="status")
    rows = store.connection.execute(
        f"{_SELECT}"
        " WHERE (? IS NULL OR patients.status = ?)"
        " AND (? IS NULL OR species.slug = ?)"
        " AND (? IS NULL OR enclosures.slug = ?)"
        " ORDER BY patients.admitted_at, patients.id",
        (status, status, species_slug, species_slug, enclosure_slug, enclosure_slug),
    ).fetchall()
    return [_from_row(row) for row in rows]


def count_patients(store: Store, *, status: str | None = None) -> int:
    if status is not None:
        require_choice(status, PATIENT_STATUSES, field="status")
    row = store.connection.execute(
        "SELECT COUNT(*) AS total FROM patients WHERE (? IS NULL OR status = ?)",
        (status, status),
    ).fetchone()
    return int(row["total"])


def transition_patient(
    store: Store,
    *,
    actor: str,
    code: str,
    new_status: str,
    now: datetime | None = None,
) -> Patient:
    actor = require_actor(actor)
    require_choice(new_status, PATIENT_STATUSES, field="status")
    moment = now if now is not None else datetime.now(timezone.utc)
    stamp = format_timestamp(moment)
    with store.transaction() as conn:
        row = conn.execute(
            "SELECT patients.status, enclosures.slug AS enclosure_slug"
            " FROM patients"
            " LEFT JOIN enclosures ON enclosures.id = patients.enclosure_id"
            " WHERE patients.code = ?",
            (code,),
        ).fetchone()
        if row is None:
            raise NotFoundError(f"no such patient: {code}")
        current = str(row["status"])
        if new_status == current:
            raise StateTransitionError(f"patient {code} is already {new_status}")
        if new_status not in _ALLOWED_TRANSITIONS[current]:
            raise StateTransitionError(f"patient {code} cannot move from {current} to {new_status}")
        terminal = new_status in TERMINAL_STATUSES
        closed_at = stamp if terminal else None
        # A terminal patient no longer occupies an enclosure; vacating in
        # the same transaction keeps occupancy honest without a second step.
        conn.execute(
            "UPDATE patients SET status = ?, closed_at = ?,"
            " enclosure_id = CASE WHEN ? THEN NULL ELSE enclosure_id END,"
            " updated_at = ? WHERE code = ?",
            (new_status, closed_at, int(terminal), stamp, code),
        )
        detail = f"{current} -> {new_status}"
        if terminal and row["enclosure_slug"] is not None:
            detail += f"; vacated {row['enclosure_slug']}"
        store.audit(
            actor=actor,
            action=f"status:{new_status}",
            entity="patient",
            entity_id=code,
            detail=detail,
            now=now,
        )
    return get_patient(store, code)
