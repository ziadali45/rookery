"""Vehicle bookings: one vehicle, one licensed driver, no overlaps."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime

from rookery.errors import ConflictError, InvalidInputError, NotFoundError, StateTransitionError
from rookery.people import ROLES, require_active_person, require_qualification
from rookery.records import DictRecord, get_by_key, list_records
from rookery.store import Store, create_child_row, require_key_free
from rookery.validation import format_timestamp, require_actor, require_slug, stamp_now
from rookery.vehicles import VEHICLES

_SELECT = (
    "SELECT vehicle_bookings.id, vehicle_bookings.code, vehicles.slug AS vehicle_slug,"
    " people.slug AS person_slug, vehicle_bookings.starts_at, vehicle_bookings.ends_at,"
    " vehicle_bookings.purpose, vehicle_bookings.status, vehicle_bookings.cancel_reason,"
    " vehicle_bookings.created_at, vehicle_bookings.updated_at FROM vehicle_bookings"
    " JOIN vehicles ON vehicles.id = vehicle_bookings.vehicle_id"
    " JOIN people ON people.id = vehicle_bookings.person_id"
)


@dataclass(frozen=True)
class VehicleBooking(DictRecord):
    id: int
    code: str
    vehicle_slug: str
    person_slug: str
    starts_at: str
    ends_at: str
    purpose: str
    status: str
    cancel_reason: str
    created_at: str
    updated_at: str


def book_vehicle(
    store: Store,
    *,
    actor: str,
    code: str,
    vehicle_slug: str,
    person_slug: str,
    starts_at: datetime,
    ends_at: datetime,
    purpose: str = "",
    now: datetime | None = None,
) -> VehicleBooking:
    actor = require_actor(actor)
    code = require_slug(code, field="booking code")
    if ends_at <= starts_at:
        raise InvalidInputError("ends_at must be after starts_at")
    start, end = format_timestamp(starts_at), format_timestamp(ends_at)

    def check(conn: sqlite3.Connection) -> dict[str, object]:
        vehicle = VEHICLES.require_row(conn, vehicle_slug)
        if str(vehicle["status"]) != "active":
            raise StateTransitionError(f"vehicle {vehicle_slug} is {vehicle['status']}")
        person = require_active_person(conn, person_slug, roles=frozenset(ROLES), label="driver")
        require_qualification(
            conn, int(person["id"]), slug=person_slug, kind="driving", day=starts_at.date()
        )
        require_key_free(conn, "vehicle_bookings", "code", code, label="vehicle booking")
        clash = conn.execute(
            "SELECT code FROM vehicle_bookings WHERE status = 'booked'"
            " AND (vehicle_id = ? OR person_id = ?)"
            " AND starts_at < ? AND ends_at > ?",
            (int(vehicle["id"]), int(person["id"]), end, start),
        ).fetchone()
        if clash is not None:
            raise ConflictError(f"booking overlaps {clash['code']}")
        return {
            "vehicle_id": int(vehicle["id"]),
            "person_id": int(person["id"]),
            "updated_at": stamp_now(now),
        }

    create_child_row(
        store,
        "vehicle_bookings",
        {
            "code": code,
            "starts_at": start,
            "ends_at": end,
            "purpose": purpose.strip(),
            "status": "booked",
            "cancel_reason": "",
        },
        actor=actor,
        action="vehicle:book",
        entity="vehicle",
        entity_id=vehicle_slug,
        detail=code,
        now=now,
        check=check,
    )
    return get_booking(store, code)


def get_booking(store: Store, code: str) -> VehicleBooking:
    return get_by_key(
        store.connection,
        VehicleBooking,
        _SELECT,
        table="vehicle_bookings",
        column="code",
        label="vehicle booking",
        key=code,
    )


def list_bookings(
    store: Store, *, vehicle_slug: str | None = None, status: str | None = None
) -> list[VehicleBooking]:
    return list_records(
        store.connection,
        VehicleBooking,
        f"{_SELECT} WHERE (? IS NULL OR vehicles.slug = ?)"
        " AND (? IS NULL OR vehicle_bookings.status = ?)"
        " ORDER BY vehicle_bookings.starts_at, vehicle_bookings.id",
        (vehicle_slug, vehicle_slug, status, status),
    )


def cancel_booking(
    store: Store, *, actor: str, code: str, reason: str, now: datetime | None = None
) -> VehicleBooking:
    actor = require_actor(actor)
    if not reason.strip():
        raise InvalidInputError("cancelling a booking needs a reason")
    with store.transaction() as conn:
        row = conn.execute("SELECT status FROM vehicle_bookings WHERE code = ?", (code,)).fetchone()
        if row is None:
            raise NotFoundError(f"no such vehicle booking: {code}")
        if str(row["status"]) != "booked":
            raise StateTransitionError(f"booking {code} is {row['status']}")
        conn.execute(
            "UPDATE vehicle_bookings SET status = 'cancelled', cancel_reason = ?,"
            " updated_at = ? WHERE code = ?",
            (reason.strip(), stamp_now(now), code),
        )
        store.audit(actor, "vehicle:booking-cancel", "vehicle_booking", code, reason.strip(), now)
    return get_booking(store, code)
