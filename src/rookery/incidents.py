"""Incidents: injuries, escapes, bites, and near misses.

An incident links whoever and whatever it touched — person, patient,
enclosure — and stays open until its follow-up actions are done.
Severity is declared at report time and never quietly downgraded.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime

from rookery.errors import InvalidInputError, NotFoundError
from rookery.maintenance import enclosure_id
from rookery.people import ROLES, require_active_person
from rookery.records import DictRecord, row_record
from rookery.store import Store, insert_row, require_key_free
from rookery.validation import (
    current_moment,
    format_timestamp,
    require_actor,
    require_choice,
    require_name,
    require_optional_choice,
    require_slug,
    stamp_now,
)

INCIDENT_KINDS = ("injury", "escape", "bite", "near-miss", "other")
INCIDENT_SEVERITIES = ("low", "medium", "high", "critical")
INCIDENT_STATUSES = ("open", "closed")


@dataclass(frozen=True)
class Incident(DictRecord):
    id: int
    code: str
    kind: str
    severity: str
    occurred_at: str
    reported_by_slug: str
    person_slug: str | None
    patient_code: str | None
    enclosure_slug: str | None
    description: str
    status: str
    closed_at: str | None
    closure_note: str
    created_at: str
    updated_at: str


_SELECT = (
    "SELECT incidents.*, reporter.slug AS reported_by_slug,"
    " person.slug AS person_slug, patients.code AS patient_code,"
    " enclosures.slug AS enclosure_slug FROM incidents"
    " JOIN people reporter ON reporter.id = incidents.reported_by_id"
    " LEFT JOIN people person ON person.id = incidents.person_id"
    " LEFT JOIN patients ON patients.id = incidents.patient_id"
    " LEFT JOIN enclosures ON enclosures.id = incidents.enclosure_id"
)


def _person_id(conn: sqlite3.Connection, slug: str) -> int:
    row = conn.execute("SELECT id FROM people WHERE slug = ?", (slug,)).fetchone()
    if row is None:
        raise NotFoundError(f"no such person: {slug}")
    return int(row["id"])


def report_incident(
    store: Store,
    *,
    actor: str,
    code: str,
    kind: str,
    severity: str,
    occurred_at: datetime,
    reported_by_slug: str,
    description: str,
    person_slug: str | None = None,
    patient_code: str | None = None,
    enclosure_slug: str | None = None,
    now: datetime | None = None,
) -> Incident:
    actor = require_actor(actor)
    code = require_slug(code, field="code")
    require_choice(kind, INCIDENT_KINDS, field="kind")
    require_choice(severity, INCIDENT_SEVERITIES, field="severity")
    description = require_name(description, field="description")
    if occurred_at > current_moment(now):
        raise InvalidInputError("occurred_at is in the future")
    if kind in ("injury", "bite") and person_slug is None and patient_code is None:
        raise InvalidInputError(f"{kind} incident must name the person or patient hurt")
    if kind == "escape" and patient_code is None:
        raise InvalidInputError("escape incident must name the patient")
    moment = stamp_now(now)
    with store.transaction() as conn:
        reporter = require_active_person(
            conn, reported_by_slug, roles=frozenset(ROLES), label="reporter"
        )
        require_key_free(conn, "incidents", "code", code, label="incident")
        patient_id = None
        if patient_code is not None:
            patient = conn.execute(
                "SELECT id FROM patients WHERE code = ?", (patient_code,)
            ).fetchone()
            if patient is None:
                raise NotFoundError(f"no such patient: {patient_code}")
            patient_id = int(patient["id"])
        insert_row(
            conn,
            "incidents",
            {
                "code": code,
                "kind": kind,
                "severity": severity,
                "occurred_at": format_timestamp(occurred_at),
                "reported_by_id": int(reporter["id"]),
                "person_id": _person_id(conn, person_slug) if person_slug else None,
                "patient_id": patient_id,
                "enclosure_id": enclosure_id(conn, enclosure_slug) if enclosure_slug else None,
                "description": description,
                "status": "open",
                "created_at": moment,
                "updated_at": moment,
            },
        )
        store.audit(
            actor=actor,
            action="report",
            entity="incident",
            entity_id=code,
            detail=f"{kind} severity={severity}",
            now=now,
        )
    return get_incident(store, code)


def get_incident(store: Store, code: str) -> Incident:
    row = store.connection.execute(_SELECT + " WHERE incidents.code = ?", (code,)).fetchone()
    if row is None:
        raise NotFoundError(f"no such incident: {code}")
    return row_record(Incident, row)


def list_incidents(
    store: Store,
    *,
    status: str | None = None,
    kind: str | None = None,
    severity: str | None = None,
) -> list[Incident]:
    require_optional_choice(status, INCIDENT_STATUSES, field="status")
    require_optional_choice(kind, INCIDENT_KINDS, field="kind")
    require_optional_choice(severity, INCIDENT_SEVERITIES, field="severity")
    rows = store.connection.execute(
        _SELECT + " WHERE (? IS NULL OR incidents.status = ?)"
        " AND (? IS NULL OR incidents.kind = ?)"
        " AND (? IS NULL OR incidents.severity = ?)"
        " ORDER BY incidents.occurred_at DESC, incidents.id DESC",
        (status, status, kind, kind, severity, severity),
    ).fetchall()
    return [row_record(Incident, row) for row in rows]
