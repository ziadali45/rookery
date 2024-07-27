"""Events and open days: capacity, waitlist, check-in.

Bookings confirm while confirmed seats plus the request fit the
capacity, otherwise they waitlist whole (never split a party).
Cancelling a confirmed booking promotes waitlisted parties in
booking order while they fit. Check-in is confirmed bookings only.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime

from rookery.errors import ConflictError, NotFoundError, StateTransitionError
from rookery.records import DictRecord, list_records, row_record
from rookery.store import Store, create_slug_row, fetch_by_slug, insert_row
from rookery.validation import (
    format_timestamp,
    require_actor,
    require_email,
    require_name,
    require_positive_int,
    slugify,
    stamp_now,
)

_SELECT = (
    "SELECT event_bookings.*, events.slug AS event_slug FROM event_bookings"
    " JOIN events ON events.id = event_bookings.event_id"
)


@dataclass(frozen=True)
class Event(DictRecord):
    id: int
    slug: str
    title: str
    starts_at: str
    capacity: int
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class EventBooking(DictRecord):
    id: int
    event_slug: str
    name: str
    email: str
    seats: int
    status: str
    checked_in: int
    created_at: str


def create_event(
    store: Store,
    *,
    actor: str,
    title: str,
    starts_at: datetime,
    capacity: int,
    now: datetime | None = None,
) -> Event:
    actor = require_actor(actor)
    title = require_name(title, field="title")
    require_positive_int(capacity, field="capacity")
    slug = slugify(title)
    values = {
        "slug": slug,
        "title": title,
        "starts_at": format_timestamp(starts_at),
        "capacity": capacity,
    }
    create_slug_row(
        store, "events", slug, label="event", entity="event", actor=actor, values=values, now=now
    )
    return get_event(store, slug)


def get_event(store: Store, slug: str) -> Event:
    return row_record(Event, fetch_by_slug(store.connection, "events", slug, label="event"))


def list_events(store: Store) -> list[Event]:
    return list_records(store.connection, Event, "SELECT * FROM events ORDER BY starts_at, id")


def _confirmed_seats(conn: sqlite3.Connection, event_id: int) -> int:
    row = conn.execute(
        "SELECT COALESCE(SUM(seats), 0) AS total FROM event_bookings"
        " WHERE event_id = ? AND status = 'confirmed'",
        (event_id,),
    ).fetchone()
    return int(row["total"])


def book_event(
    store: Store,
    *,
    actor: str,
    event_slug: str,
    name: str,
    email: str,
    seats: int,
    now: datetime | None = None,
) -> EventBooking:
    actor = require_actor(actor)
    name = require_name(name)
    email = require_email(email)
    require_positive_int(seats, field="seats")
    with store.transaction() as conn:
        event = fetch_by_slug(conn, "events", event_slug, label="event")
        if conn.execute(
            "SELECT id FROM event_bookings WHERE event_id = ? AND email = ?",
            (int(event["id"]), email),
        ).fetchone():
            raise ConflictError(f"booking already exists for {email}")
        fits = _confirmed_seats(conn, int(event["id"])) + seats <= int(event["capacity"])
        status = "confirmed" if fits else "waitlisted"
        booking_id = insert_row(
            conn,
            "event_bookings",
            {
                "event_id": int(event["id"]),
                "name": name,
                "email": email,
                "seats": seats,
                "status": status,
                "created_at": stamp_now(now),
            },
        )
        store.audit(actor, "book", "event", event_slug, f"email={email} status={status}", now)
    return get_booking(store, booking_id)


def get_booking(store: Store, booking_id: int) -> EventBooking:
    row = store.connection.execute(f"{_SELECT} WHERE event_bookings.id = ?", (booking_id,))
    found = row.fetchone()
    if found is None:
        raise NotFoundError(f"no such event booking: {booking_id}")
    return row_record(EventBooking, found)


def list_bookings(store: Store, event_slug: str) -> list[EventBooking]:
    get_event(store, event_slug)
    return list_records(
        store.connection,
        EventBooking,
        f"{_SELECT} WHERE events.slug = ? ORDER BY event_bookings.id",
        (event_slug,),
    )


def _booking_row(conn: sqlite3.Connection, booking_id: int) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM event_bookings WHERE id = ?", (booking_id,)).fetchone()
    if row is None:
        raise NotFoundError(f"no such event booking: {booking_id}")
    result: sqlite3.Row = row
    return result


def cancel_booking(
    store: Store, *, actor: str, booking_id: int, now: datetime | None = None
) -> EventBooking:
    """Cancel, then promote waitlisted parties in order while they fit."""
    actor = require_actor(actor)
    with store.transaction() as conn:
        row = _booking_row(conn, booking_id)
        if row["status"] == "cancelled":
            raise StateTransitionError(f"booking {booking_id} is already cancelled")
        conn.execute(
            "UPDATE event_bookings SET status = 'cancelled', checked_in = 0 WHERE id = ?",
            (booking_id,),
        )
        event_id = int(row["event_id"])
        event = conn.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone()
        waiting = conn.execute(
            "SELECT * FROM event_bookings WHERE event_id = ? AND status = 'waitlisted' ORDER BY id",
            (event_id,),
        ).fetchall()
        for candidate in waiting:
            if _confirmed_seats(conn, event_id) + int(candidate["seats"]) <= int(event["capacity"]):
                conn.execute(
                    "UPDATE event_bookings SET status = 'confirmed' WHERE id = ?",
                    (int(candidate["id"]),),
                )
        store.audit(
            actor, "cancel-booking", "event", str(event["slug"]), f"booking={booking_id}", now
        )
    return get_booking(store, booking_id)


def check_in_booking(
    store: Store, *, actor: str, booking_id: int, now: datetime | None = None
) -> EventBooking:
    actor = require_actor(actor)
    with store.transaction() as conn:
        row = _booking_row(conn, booking_id)
        if row["status"] != "confirmed":
            raise StateTransitionError(f"booking {booking_id} is not confirmed")
        if int(row["checked_in"]):
            raise StateTransitionError(f"booking {booking_id} already checked in")
        conn.execute("UPDATE event_bookings SET checked_in = 1 WHERE id = ?", (booking_id,))
        event = conn.execute(
            "SELECT slug FROM events WHERE id = ?", (int(row["event_id"]),)
        ).fetchone()
        store.audit(actor, "check-in", "event", str(event["slug"]), f"booking={booking_id}", now)
    return get_booking(store, booking_id)
