"""Enrolments: seats, the waitlist, and promotion on cancellation.

Capacity is enforced inside the transaction that takes the seat, and
the waitlist promotes in enrolment order inside the transaction that
frees one, so two concurrent enrolments cannot both claim the last
seat or skip the queue.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from rookery.errors import ConflictError, NotFoundError
from rookery.people import ROLES, require_active_person
from rookery.records import DictRecord, fetch_record, list_records
from rookery.store import Store, insert_row
from rookery.training import get_session
from rookery.validation import require_actor, stamp_now


@dataclass(frozen=True)
class Enrolment(DictRecord):
    id: int
    session_code: str
    person_slug: str
    status: str
    enrolled_at: str
    updated_at: str


_SELECT = (
    "SELECT enrolments.*, course_sessions.code AS session_code,"
    " people.slug AS person_slug FROM enrolments"
    " JOIN course_sessions ON course_sessions.id = enrolments.session_id"
    " JOIN people ON people.id = enrolments.person_id"
)


def get_enrolment(store: Store, session_code: str, person_slug: str) -> Enrolment:
    return fetch_record(
        store.connection,
        Enrolment,
        _SELECT + " WHERE course_sessions.code = ? AND people.slug = ?",
        (session_code, person_slug),
        label="enrolment",
        key=f"{person_slug} in {session_code}",
    )


def list_enrolments(store: Store, session_code: str) -> list[Enrolment]:
    get_session(store, session_code)
    return list_records(
        store.connection,
        Enrolment,
        _SELECT + " WHERE course_sessions.code = ? ORDER BY enrolments.enrolled_at, enrolments.id",
        (session_code,),
    )


def enrol(
    store: Store,
    *,
    actor: str,
    session_code: str,
    person_slug: str,
    now: datetime | None = None,
) -> Enrolment:
    """Enrol an active person, waitlisting explicitly when full."""
    actor = require_actor(actor)
    moment = stamp_now(now)
    with store.transaction() as conn:
        session = conn.execute(
            "SELECT id, capacity, status FROM course_sessions WHERE code = ?",
            (session_code,),
        ).fetchone()
        if session is None:
            raise NotFoundError(f"no such session: {session_code}")
        if str(session["status"]) != "scheduled":
            raise ConflictError(f"session {session_code} is {session['status']}")
        person = require_active_person(conn, person_slug, roles=frozenset(ROLES), label="learner")
        existing = conn.execute(
            "SELECT status FROM enrolments WHERE session_id = ? AND person_id = ?",
            (int(session["id"]), int(person["id"])),
        ).fetchone()
        if existing is not None and str(existing["status"]) != "cancelled":
            raise ConflictError(f"{person_slug} is already {existing['status']} in {session_code}")
        taken = conn.execute(
            "SELECT COUNT(*) AS total FROM enrolments WHERE session_id = ? AND status = 'enrolled'",
            (int(session["id"]),),
        ).fetchone()
        status = "enrolled" if int(taken["total"]) < int(session["capacity"]) else "waitlisted"
        if existing is not None:
            conn.execute(
                "UPDATE enrolments SET status = ?, enrolled_at = ?, updated_at = ?"
                " WHERE session_id = ? AND person_id = ?",
                (status, moment, moment, int(session["id"]), int(person["id"])),
            )
        else:
            insert_row(
                conn,
                "enrolments",
                {
                    "session_id": int(session["id"]),
                    "person_id": int(person["id"]),
                    "status": status,
                    "enrolled_at": moment,
                    "updated_at": moment,
                },
            )
        store.audit(
            actor=actor,
            action=f"enrol:{status}",
            entity="course-session",
            entity_id=session_code,
            detail=f"person={person_slug}",
            now=now,
        )
    return get_enrolment(store, session_code, person_slug)


def cancel_enrolment(
    store: Store,
    *,
    actor: str,
    session_code: str,
    person_slug: str,
    now: datetime | None = None,
) -> Enrolment:
    """Cancel an enrolment, promoting the longest-waiting learner."""
    actor = require_actor(actor)
    moment = stamp_now(now)
    with store.transaction() as conn:
        row = conn.execute(
            "SELECT enrolments.id, enrolments.status, enrolments.session_id"
            " FROM enrolments"
            " JOIN course_sessions ON course_sessions.id = enrolments.session_id"
            " JOIN people ON people.id = enrolments.person_id"
            " WHERE course_sessions.code = ? AND people.slug = ?",
            (session_code, person_slug),
        ).fetchone()
        if row is None:
            raise NotFoundError(f"no enrolment for {person_slug} in {session_code}")
        if str(row["status"]) == "cancelled":
            raise ConflictError(f"{person_slug} already cancelled {session_code}")
        was_enrolled = str(row["status"]) == "enrolled"
        conn.execute(
            "UPDATE enrolments SET status = 'cancelled', updated_at = ? WHERE id = ?",
            (moment, int(row["id"])),
        )
        promoted: str | None = None
        if was_enrolled:
            waiting = conn.execute(
                "SELECT enrolments.id, people.slug AS slug FROM enrolments"
                " JOIN people ON people.id = enrolments.person_id"
                " WHERE enrolments.session_id = ? AND enrolments.status = 'waitlisted'"
                " ORDER BY enrolments.enrolled_at, enrolments.id LIMIT 1",
                (int(row["session_id"]),),
            ).fetchone()
            if waiting is not None:
                conn.execute(
                    "UPDATE enrolments SET status = 'enrolled', updated_at = ? WHERE id = ?",
                    (moment, int(waiting["id"])),
                )
                promoted = str(waiting["slug"])
        detail = f"person={person_slug}"
        if promoted is not None:
            detail += f"; promoted={promoted}"
        store.audit(
            actor=actor,
            action="enrol:cancelled",
            entity="course-session",
            entity_id=session_code,
            detail=detail,
            now=now,
        )
    return get_enrolment(store, session_code, person_slug)
