"""Training: courses and their scheduled sessions.

A course may grant a dated qualification on completion; the grant is
derived from attendance at a completed session, never from enrolment
alone. Enrolments and the waitlist live in :mod:`rookery.enrolments`;
completion and attendance in :mod:`rookery.training_completion`.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from rookery.errors import ConflictError, InvalidInputError, PermissionRuleError
from rookery.people import QUALIFICATION_KINDS, ROLES, is_qualified_on, require_active_person
from rookery.records import DictRecord, fetch_record, list_records, row_record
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
    return list_records(store.connection, Course, "SELECT * FROM courses ORDER BY title, id")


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
    return list_records(
        store.connection,
        CourseSession,
        _SESSION_SELECT + " WHERE (? IS NULL OR courses.slug = ?)"
        " AND (? IS NULL OR course_sessions.status = ?)"
        " ORDER BY course_sessions.starts_at, course_sessions.id",
        (course_slug, course_slug, status, status),
    )


def get_session(store: Store, code: str) -> CourseSession:
    return fetch_record(
        store.connection,
        CourseSession,
        _SESSION_SELECT + " WHERE course_sessions.code = ?",
        (code,),
        label="session",
        key=code,
    )
