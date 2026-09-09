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

from dataclasses import dataclass
from datetime import datetime, timezone

from rookery.errors import ConflictError, NotFoundError
from rookery.housing import validate_housing
from rookery.housing_stays import close_stay, open_stay
from rookery.patient_refs import TERMINAL_STATUSES
from rookery.records import DictRecord, list_filtered, row_record
from rookery.release_gate import require_permit_clearance, require_release_clearance
from rookery.species import get_species
from rookery.store import Store, require_key_free
from rookery.transitions import require_transition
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

SEXES = ("unknown", "female", "male")
AGE_CLASSES = ("juvenile", "subadult", "adult", "unknown")
ADMISSION_CAUSES = (
    "injured",
    "orphaned",
    "sick",
    "entangled",
    "displaced",
    "confiscated",
    "other",
    "unknown",
)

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
class Patient(DictRecord):
    id: int
    code: str
    species_slug: str
    enclosure_slug: str | None
    name: str
    status: str
    quarantined: bool
    sex: str
    age_class: str
    admission_cause: str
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


_SELECT = (
    "SELECT patients.*, species.slug AS species_slug, enclosures.slug AS enclosure_slug"
    " FROM patients"
    " JOIN species ON species.id = patients.species_id"
    " LEFT JOIN enclosures ON enclosures.id = patients.enclosure_id"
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
    admission_cause: str = "unknown",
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
    require_choice(admission_cause, ADMISSION_CAUSES, field="admission_cause")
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
        require_key_free(conn, "patients", "code", code, label="patient")
        cursor = conn.execute(
            "INSERT INTO patients"
            " (code, species_id, enclosure_id, name, status, quarantined, sex, age_class,"
            "  admission_cause, weight_g, found_location, condition_notes,"
            "  admitted_at, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, 'admitted', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                int(species_row["id"]),
                enclosure_id,
                name,
                int(quarantined),
                sex,
                age_class,
                admission_cause,
                weight_g,
                found_location.strip(),
                condition_notes.strip(),
                admitted_stamp,
                stamp,
                stamp,
            ),
        )
        if enclosure_id is not None:
            open_stay(
                conn,
                patient_id=int(cursor.lastrowid or 0),
                enclosure_id=enclosure_id,
                stamp=admitted_stamp,
            )
        store.audit(actor, "admit", "patient", code, f"species={species_slug}", now)
    return get_patient(store, code)


def get_patient(store: Store, code: str) -> Patient:
    row = store.connection.execute(f"{_SELECT} WHERE patients.code = ?", (code,)).fetchone()
    if row is None:
        raise NotFoundError(f"no such patient: {code}")
    return row_record(Patient, row)


def list_patients(
    store: Store,
    *,
    status: str | None = None,
    species_slug: str | None = None,
    enclosure_slug: str | None = None,
) -> list[Patient]:
    if status is not None:
        require_choice(status, PATIENT_STATUSES, field="status")
    return list_filtered(
        store.connection,
        Patient,
        _SELECT,
        filters={
            "patients.status": status,
            "species.slug": species_slug,
            "enclosures.slug": enclosure_slug,
        },
        order_by="patients.admitted_at, patients.id",
    )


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
            "SELECT patients.id, patients.status, patients.species_id,"
            " enclosures.slug AS enclosure_slug"
            " FROM patients"
            " LEFT JOIN enclosures ON enclosures.id = patients.enclosure_id"
            " WHERE patients.code = ?",
            (code,),
        ).fetchone()
        if row is None:
            raise NotFoundError(f"no such patient: {code}")
        current = str(row["status"])
        require_transition(
            label="patient",
            key=code,
            current=current,
            new_status=new_status,
            allowed=_ALLOWED_TRANSITIONS,
        )
        assessment_id: int | None = None
        if new_status == "released":
            assessment_id = require_release_clearance(
                conn, patient_id=int(row["id"]), patient_code=code, on=moment.date()
            )
            require_permit_clearance(
                conn,
                patient_code=code,
                species_id=int(row["species_id"]),
                on=moment.date(),
            )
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
        if terminal:
            close_stay(conn, patient_id=int(row["id"]), stamp=stamp)
        detail = f"{current} -> {new_status}"
        if assessment_id is not None:
            detail += f"; assessment {assessment_id}"
        if terminal and row["enclosure_slug"] is not None:
            detail += f"; vacated {row['enclosure_slug']}"
        store.audit(actor, f"status:{new_status}", "patient", code, detail, now)
    return get_patient(store, code)
