"""Intake: finder reports before an animal becomes a patient.

A report is what a member of the public tells the centre: where and
when the animal was found, what shape it seemed to be in, and how to
reach the finder. Triage priority is a stated scoring rule, never a
guess stored without its reasons: bleeding, trapped, and dependent
young dominate, then condition and age class.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime

from rookery.errors import ConflictError, NotFoundError, StateTransitionError
from rookery.patients import AGE_CLASSES
from rookery.records import DictRecord, row_record
from rookery.store import Store, insert_row
from rookery.validation import (
    current_moment,
    require_actor,
    require_choice,
    require_name,
    require_not_future_timestamp,
    require_slug,
    stamp_now,
)

INTAKE_CONDITIONS = ("injured", "orphaned", "sick", "entangled", "healthy", "other")
INTAKE_STATUSES = ("new", "triaged", "transporting", "admitted", "closed")
INTAKE_OUTCOMES = ("admitted", "released-on-site", "deceased-on-arrival", "referred")
OPEN_INTAKE_STATUSES = ("new", "triaged", "transporting")

_CONDITION_POINTS = {
    "injured": 25,
    "entangled": 25,
    "sick": 15,
    "orphaned": 15,
    "other": 5,
    "healthy": 0,
}
_AGE_POINTS = {"juvenile": 10, "subadult": 5, "adult": 0, "unknown": 0}


def priority_score(
    *,
    condition: str,
    age_class: str,
    bleeding: bool,
    trapped: bool,
    dependent_young: bool,
) -> int:
    """Triage score 0-100 from stated weights; higher is sooner."""
    require_choice(condition, INTAKE_CONDITIONS, field="condition")
    require_choice(age_class, AGE_CLASSES, field="age_class")
    score = _CONDITION_POINTS[condition] + _AGE_POINTS[age_class]
    score += 40 if bleeding else 0
    score += 30 if trapped else 0
    score += 20 if dependent_young else 0
    return min(score, 100)


@dataclass(frozen=True)
class IntakeReport(DictRecord):
    id: int
    code: str
    reporter_name: str
    reporter_contact: str
    found_location: str
    found_at: str
    circumstances: str
    species_guess: str
    species_slug: str | None
    condition: str
    age_class: str
    bleeding: bool
    trapped: bool
    dependent_young: bool
    priority_score: int
    status: str
    outcome: str | None
    patient_code: str | None
    duplicate_of_code: str | None
    closed_at: str | None
    created_at: str
    updated_at: str


INTAKE_SELECT = (
    "SELECT intake_reports.*, species.slug AS species_slug,"
    " patients.code AS patient_code, dup.code AS duplicate_of_code"
    " FROM intake_reports"
    " LEFT JOIN species ON species.id = intake_reports.species_id"
    " LEFT JOIN patients ON patients.id = intake_reports.patient_id"
    " LEFT JOIN intake_reports dup ON dup.id = intake_reports.duplicate_of_id"
)


def get_intake_report(store: Store, code: str) -> IntakeReport:
    row = store.connection.execute(
        f"{INTAKE_SELECT} WHERE intake_reports.code = ?", (code,)
    ).fetchone()
    if row is None:
        raise NotFoundError(f"no such intake report: {code}")
    return row_record(IntakeReport, row)


def require_open_intake(conn: sqlite3.Connection, code: str) -> sqlite3.Row:
    """Open report row inside a write transaction, or a typed refusal.

    One home for the open-report rule outcomes, conversion, duplicate
    marking, and transport assignment share.
    """
    row: sqlite3.Row | None = conn.execute(
        f"{INTAKE_SELECT} WHERE intake_reports.code = ?", (code,)
    ).fetchone()
    if row is None:
        raise NotFoundError(f"no such intake report: {code}")
    if str(row["status"]) not in OPEN_INTAKE_STATUSES:
        raise StateTransitionError(f"intake report {code} is not open")
    return row


def create_intake_report(
    store: Store,
    *,
    actor: str,
    code: str,
    found_location: str,
    found_at: datetime,
    condition: str,
    reporter_name: str = "",
    reporter_contact: str = "",
    circumstances: str = "",
    species_guess: str = "",
    species_slug: str | None = None,
    age_class: str = "unknown",
    bleeding: bool = False,
    trapped: bool = False,
    dependent_young: bool = False,
    now: datetime | None = None,
) -> IntakeReport:
    actor = require_actor(actor)
    code = require_slug(code, field="intake code")
    found_location = require_name(found_location, field="found_location")
    score = priority_score(
        condition=condition,
        age_class=age_class,
        bleeding=bleeding,
        trapped=trapped,
        dependent_young=dependent_young,
    )
    moment = current_moment(now)
    found_stamp = require_not_future_timestamp(found_at, moment, field="found_at")
    stamp = stamp_now(moment)
    with store.transaction() as conn:
        species_id: int | None = None
        if species_slug is not None:
            row = conn.execute("SELECT id FROM species WHERE slug = ?", (species_slug,)).fetchone()
            if row is None:
                raise NotFoundError(f"no such species: {species_slug}")
            species_id = int(row["id"])
        clash = conn.execute("SELECT id FROM intake_reports WHERE code = ?", (code,)).fetchone()
        if clash is not None:
            raise ConflictError(f"intake report already exists: {code}")
        insert_row(
            conn,
            "intake_reports",
            {
                "code": code,
                "reporter_name": reporter_name.strip(),
                "reporter_contact": reporter_contact.strip(),
                "found_location": found_location,
                "found_at": found_stamp,
                "circumstances": circumstances.strip(),
                "species_guess": species_guess.strip(),
                "species_id": species_id,
                "condition": condition,
                "age_class": age_class,
                "bleeding": int(bleeding),
                "trapped": int(trapped),
                "dependent_young": int(dependent_young),
                "priority_score": score,
                "created_at": stamp,
                "updated_at": stamp,
            },
        )
        store.audit(
            actor=actor,
            action="report",
            entity="intake",
            entity_id=code,
            detail=f"condition={condition} priority={score}",
            now=now,
        )
    return get_intake_report(store, code)


def list_intake_reports(
    store: Store, *, status: str | None = None, min_priority: int | None = None
) -> list[IntakeReport]:
    if status is not None:
        require_choice(status, INTAKE_STATUSES, field="status")
    rows = store.connection.execute(
        f"{INTAKE_SELECT}"
        " WHERE (? IS NULL OR intake_reports.status = ?)"
        " AND (? IS NULL OR intake_reports.priority_score >= ?)"
        " ORDER BY intake_reports.priority_score DESC,"
        " intake_reports.found_at, intake_reports.id",
        (status, status, min_priority, min_priority),
    ).fetchall()
    return [row_record(IntakeReport, row) for row in rows]


def triage_queue(store: Store) -> list[IntakeReport]:
    """Open reports, most urgent first; ties go to the earliest found."""
    placeholders = ", ".join("?" for _ in OPEN_INTAKE_STATUSES)
    rows = store.connection.execute(
        f"{INTAKE_SELECT} WHERE intake_reports.status IN ({placeholders})"
        " ORDER BY intake_reports.priority_score DESC,"
        " intake_reports.found_at, intake_reports.id",
        OPEN_INTAKE_STATUSES,
    ).fetchall()
    return [row_record(IntakeReport, row) for row in rows]


def mark_triaged(
    store: Store, *, actor: str, code: str, now: datetime | None = None
) -> IntakeReport:
    actor = require_actor(actor)
    stamp = stamp_now(now)
    with store.transaction() as conn:
        row = conn.execute("SELECT status FROM intake_reports WHERE code = ?", (code,)).fetchone()
        if row is None:
            raise NotFoundError(f"no such intake report: {code}")
        if str(row["status"]) != "new":
            raise StateTransitionError(
                f"intake report {code} is {row['status']}; only new reports triage"
            )
        conn.execute(
            "UPDATE intake_reports SET status = 'triaged', updated_at = ? WHERE code = ?",
            (stamp, code),
        )
        store.audit(actor=actor, action="triage", entity="intake", entity_id=code, now=now)
    return get_intake_report(store, code)
