"""Training: courses, sessions, enrolments, and attendance.

A course may grant a dated qualification on completion; the grant is
derived from attendance at a completed session, never from enrolment
alone. Sessions have real capacity, and the waitlist promotes in
enrolment order inside the transaction that frees a seat.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from rookery.errors import ConflictError, InvalidInputError, NotFoundError, PermissionRuleError
from rookery.people import QUALIFICATION_KINDS, ROLES, is_qualified_on, require_active_person
from rookery.records import DictRecord, row_record
from rookery.store import Store, fetch_by_slug, insert_row, require_key_free, require_slug_free
from rookery.validation import (
    format_timestamp,
    require_actor,
    require_choice,
    require_name,
    require_optional_choice,
    require_positive_int,
    require_slug,
    slugify,
    stamp_now,
)

SESSION_STATUSES = ("scheduled", "completed", "cancelled")


@dataclass(frozen=True)
class Course(DictRecord):
    id: int
    slug: str
    title: str
    description: str
    qualification_kind: str | None
    validity_days: int | None
    created_at: str
    updated_at: str


def create_course(
    store: Store,
    *,
    actor: str,
    title: str,
    description: str = "",
    qualification_kind: str | None = None,
    validity_days: int | None = None,
    now: datetime | None = None,
) -> Course:
    actor = require_actor(actor)
    title = require_name(title, field="title")
    require_optional_choice(qualification_kind, QUALIFICATION_KINDS, field="qualification_kind")
    if (qualification_kind is None) != (validity_days is None):
        raise InvalidInputError("qualification_kind and validity_days must be given together")
    if validity_days is not None:
        require_positive_int(validity_days, field="validity_days")
    slug = slugify(title)
    moment = stamp_now(now)
    with store.transaction() as conn:
        require_slug_free(conn, "courses", slug, label="course")
        insert_row(
            conn,
            "courses",
            {
                "slug": slug,
                "title": title,
                "description": description.strip(),
                "qualification_kind": qualification_kind,
                "validity_days": validity_days,
                "created_at": moment,
                "updated_at": moment,
            },
        )
        store.audit(actor=actor, action="create", entity="course", entity_id=slug, now=now)
    return get_course(store, slug)


def get_course(store: Store, slug: str) -> Course:
    return row_record(Course, fetch_by_slug(store.connection, "courses", slug, label="course"))


def list_courses(store: Store) -> list[Course]:
    rows = store.connection.execute("SELECT * FROM courses ORDER BY title, id").fetchall()
    return [row_record(Course, row) for row in rows]


@dataclass(frozen=True)
class CourseSession(DictRecord):
    id: int
    code: str
    course_slug: str
    trainer_slug: str
    starts_at: str
    ends_at: str
    capacity: int
    location: str
    status: str
    cancel_reason: str
    created_at: str
    updated_at: str


_SESSION_SELECT = (
    "SELECT course_sessions.*, courses.slug AS course_slug,"
    " people.slug AS trainer_slug FROM course_sessions"
    " JOIN courses ON courses.id = course_sessions.course_id"
    " JOIN people ON people.id = course_sessions.trainer_id"
)


def schedule_session(
    store: Store,
    *,
    actor: str,
    code: str,
    course_slug: str,
    trainer_slug: str,
    starts_at: datetime,
    ends_at: datetime,
    capacity: int,
    location: str = "",
    now: datetime | None = None,
) -> CourseSession:
    """Schedule a session; a granting course needs a qualified trainer."""
    actor = require_actor(actor)
    code = require_slug(code, field="code")
    require_positive_int(capacity, field="capacity")
    if ends_at <= starts_at:
        raise InvalidInputError("session ends_at must be after starts_at")
    course = get_course(store, course_slug)
    if course.qualification_kind is not None and not is_qualified_on(
        store, trainer_slug, course.qualification_kind, starts_at.date()
    ):
        raise PermissionRuleError(
            f"trainer {trainer_slug} must hold {course.qualification_kind} "
            f"valid on {starts_at.date()} to teach {course_slug}"
        )
    moment = stamp_now(now)
    with store.transaction() as conn:
        trainer = require_active_person(conn, trainer_slug, roles=frozenset(ROLES), label="trainer")
        require_key_free(conn, "course_sessions", "code", code, label="session")
        overlap = conn.execute(
            "SELECT code FROM course_sessions WHERE trainer_id = ?"
            " AND status = 'scheduled' AND starts_at < ? AND ends_at > ?",
            (int(trainer["id"]), format_timestamp(ends_at), format_timestamp(starts_at)),
        ).fetchone()
        if overlap is not None:
            raise ConflictError(f"trainer {trainer_slug} already teaches {overlap['code']} then")
        insert_row(
            conn,
            "course_sessions",
            {
                "code": code,
                "course_id": course.id,
                "trainer_id": int(trainer["id"]),
                "starts_at": format_timestamp(starts_at),
                "ends_at": format_timestamp(ends_at),
                "capacity": capacity,
                "location": location.strip(),
                "status": "scheduled",
                "created_at": moment,
                "updated_at": moment,
            },
        )
        store.audit(
            actor=actor,
            action="schedule",
            entity="course-session",
            entity_id=code,
            detail=f"{course_slug} trainer={trainer_slug}",
            now=now,
        )
    return get_session(store, code)


def list_sessions(
    store: Store, *, course_slug: str | None = None, status: str | None = None
) -> list[CourseSession]:
    if status is not None:
        require_choice(status, SESSION_STATUSES, field="status")
    rows = store.connection.execute(
        _SESSION_SELECT + " WHERE (? IS NULL OR courses.slug = ?)"
        " AND (? IS NULL OR course_sessions.status = ?)"
        " ORDER BY course_sessions.starts_at, course_sessions.id",
        (course_slug, course_slug, status, status),
    ).fetchall()
    return [row_record(CourseSession, row) for row in rows]


def list_enrolments(store: Store, session_code: str) -> list[Enrolment]:
    get_session(store, session_code)
    rows = store.connection.execute(
        _ENROLMENT_SELECT + " WHERE course_sessions.code = ?"
        " ORDER BY enrolments.enrolled_at, enrolments.id",
        (session_code,),
    ).fetchall()
    return [row_record(Enrolment, row) for row in rows]


def get_session(store: Store, code: str) -> CourseSession:
    row = store.connection.execute(
        _SESSION_SELECT + " WHERE course_sessions.code = ?", (code,)
    ).fetchone()
    if row is None:
        raise NotFoundError(f"no such session: {code}")
    return row_record(CourseSession, row)


@dataclass(frozen=True)
class Enrolment(DictRecord):
    id: int
    session_code: str
    person_slug: str
    status: str
    enrolled_at: str
    updated_at: str


_ENROLMENT_SELECT = (
    "SELECT enrolments.*, course_sessions.code AS session_code,"
    " people.slug AS person_slug FROM enrolments"
    " JOIN course_sessions ON course_sessions.id = enrolments.session_id"
    " JOIN people ON people.id = enrolments.person_id"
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


def get_enrolment(store: Store, session_code: str, person_slug: str) -> Enrolment:
    row = store.connection.execute(
        _ENROLMENT_SELECT + " WHERE course_sessions.code = ? AND people.slug = ?",
        (session_code, person_slug),
    ).fetchone()
    if row is None:
        raise NotFoundError(f"no enrolment for {person_slug} in {session_code}")
    return row_record(Enrolment, row)
