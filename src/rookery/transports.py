"""Transports: getting a reported animal to the centre.

One active person drives one animal at a time: a transport occupies
its driver from pickup until dropoff, or two hours when no dropoff
is planned yet, and overlapping assignments for the same driver
conflict inside the write transaction.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from rookery.errors import ConflictError, InvalidInputError, NotFoundError, StateTransitionError
from rookery.intake import OPEN_INTAKE_STATUSES
from rookery.people import ROLES, require_active_person
from rookery.records import DictRecord, row_record
from rookery.store import Store, insert_row
from rookery.validation import format_timestamp, require_actor, require_slug, stamp_now

TRANSPORT_STATUSES = ("assigned", "en-route", "arrived", "completed", "cancelled")
ACTIVE_TRANSPORT_STATUSES = ("assigned", "en-route", "arrived")


@dataclass(frozen=True)
class Transport(DictRecord):
    id: int
    code: str
    intake_code: str
    person_slug: str
    vehicle: str
    pickup_at: str
    dropoff_at: str | None
    status: str
    cancel_reason: str
    created_at: str
    updated_at: str


_SELECT = (
    "SELECT transports.*, intake_reports.code AS intake_code,"
    " people.slug AS person_slug FROM transports"
    " JOIN intake_reports ON intake_reports.id = transports.intake_report_id"
    " JOIN people ON people.id = transports.person_id"
)


def get_transport(store: Store, code: str) -> Transport:
    row = store.connection.execute(f"{_SELECT} WHERE transports.code = ?", (code,)).fetchone()
    if row is None:
        raise NotFoundError(f"no such transport: {code}")
    return row_record(Transport, row)


def assign_transport(
    store: Store,
    *,
    actor: str,
    code: str,
    intake_code: str,
    person_slug: str,
    pickup_at: datetime,
    dropoff_at: datetime | None = None,
    vehicle: str = "",
    now: datetime | None = None,
) -> Transport:
    actor = require_actor(actor)
    code = require_slug(code, field="transport code")
    if dropoff_at is not None and dropoff_at < pickup_at:
        raise InvalidInputError("dropoff_at is before pickup_at")
    pickup_stamp = format_timestamp(pickup_at)
    dropoff_stamp = format_timestamp(dropoff_at) if dropoff_at is not None else None
    stamp = stamp_now(now)
    with store.transaction() as conn:
        report = conn.execute(
            "SELECT id, status, found_at FROM intake_reports WHERE code = ?",
            (intake_code,),
        ).fetchone()
        if report is None:
            raise NotFoundError(f"no such intake report: {intake_code}")
        if str(report["status"]) not in OPEN_INTAKE_STATUSES:
            raise StateTransitionError(f"intake report {intake_code} is not open")
        if pickup_stamp < str(report["found_at"]):
            raise InvalidInputError("pickup_at is before the animal was found")
        person = require_active_person(conn, person_slug, roles=frozenset(ROLES), label="driver")
        clash = conn.execute("SELECT code FROM transports WHERE code = ?", (code,)).fetchone()
        if clash is not None:
            raise ConflictError(f"transport already exists: {code}")
        overlap = conn.execute(
            "SELECT code FROM transports WHERE person_id = ?"
            " AND status IN ('assigned', 'en-route', 'arrived')"
            " AND pickup_at <= COALESCE(?,"
            "   strftime('%Y-%m-%dT%H:%M:%SZ', ?, '+2 hours'))"
            " AND COALESCE(dropoff_at,"
            "   strftime('%Y-%m-%dT%H:%M:%SZ', pickup_at, '+2 hours')) >= ?",
            (int(person["id"]), dropoff_stamp, pickup_stamp, pickup_stamp),
        ).fetchone()
        if overlap is not None:
            raise ConflictError(
                f"driver {person_slug} already has transport {overlap['code']} then"
            )
        insert_row(
            conn,
            "transports",
            {
                "code": code,
                "intake_report_id": int(report["id"]),
                "person_id": int(person["id"]),
                "vehicle": vehicle.strip(),
                "pickup_at": pickup_stamp,
                "dropoff_at": dropoff_stamp,
                "created_at": stamp,
                "updated_at": stamp,
            },
        )
        conn.execute(
            "UPDATE intake_reports SET status = 'transporting', updated_at = ? WHERE code = ?",
            (stamp, intake_code),
        )
        store.audit(
            actor=actor,
            action="assign",
            entity="transport",
            entity_id=code,
            detail=f"intake={intake_code} driver={person_slug}",
            now=now,
        )
    return get_transport(store, code)


_ALLOWED: dict[str, frozenset[str]] = {
    "assigned": frozenset({"en-route", "cancelled"}),
    "en-route": frozenset({"arrived", "cancelled"}),
    "arrived": frozenset({"completed"}),
    "completed": frozenset(),
    "cancelled": frozenset(),
}


def list_transports(
    store: Store, *, status: str | None = None, person_slug: str | None = None
) -> list[Transport]:
    rows = store.connection.execute(
        f"{_SELECT} WHERE (? IS NULL OR transports.status = ?)"
        " AND (? IS NULL OR people.slug = ?)"
        " ORDER BY transports.pickup_at, transports.id",
        (status, status, person_slug, person_slug),
    ).fetchall()
    return [row_record(Transport, row) for row in rows]


def transition_transport(
    store: Store,
    *,
    actor: str,
    code: str,
    new_status: str,
    reason: str = "",
    dropoff_at: datetime | None = None,
    now: datetime | None = None,
) -> Transport:
    actor = require_actor(actor)
    stamp = stamp_now(now)
    with store.transaction() as conn:
        row = conn.execute(
            "SELECT status, pickup_at, intake_report_id FROM transports WHERE code = ?",
            (code,),
        ).fetchone()
        if row is None:
            raise NotFoundError(f"no such transport: {code}")
        current = str(row["status"])
        if new_status not in _ALLOWED.get(current, frozenset()):
            raise StateTransitionError(
                f"transport {code} cannot move from {current} to {new_status}"
            )
        if new_status == "cancelled" and not reason.strip():
            raise InvalidInputError("cancelling a transport needs a reason")
        dropoff_stamp = format_timestamp(dropoff_at) if dropoff_at is not None else None
        if dropoff_stamp is not None and dropoff_stamp < str(row["pickup_at"]):
            raise InvalidInputError("dropoff_at is before pickup_at")
        conn.execute(
            "UPDATE transports SET status = ?, cancel_reason = ?,"
            " dropoff_at = COALESCE(?, dropoff_at), updated_at = ? WHERE code = ?",
            (new_status, reason.strip(), dropoff_stamp, stamp, code),
        )
        if new_status == "cancelled":
            # The animal still needs collecting: back to the triage queue.
            conn.execute(
                "UPDATE intake_reports SET status = 'triaged', updated_at = ?"
                " WHERE id = ? AND status = 'transporting'",
                (stamp, int(row["intake_report_id"])),
            )
        store.audit(
            actor=actor,
            action=f"status:{new_status}",
            entity="transport",
            entity_id=code,
            detail=f"{current} -> {new_status}",
            now=now,
        )
    return get_transport(store, code)
