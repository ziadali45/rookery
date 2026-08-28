"""Training: courses, sessions, enrolments, and attendance.

A course may grant a dated qualification on completion; the grant is
derived from attendance at a completed session, never from enrolment
alone. Sessions have real capacity, and the waitlist promotes in
enrolment order inside the transaction that frees a seat.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from rookery.errors import InvalidInputError
from rookery.people import QUALIFICATION_KINDS
from rookery.records import DictRecord, row_record
from rookery.store import Store, fetch_by_slug, insert_row, require_slug_free
from rookery.validation import (
    require_actor,
    require_name,
    require_optional_choice,
    require_positive_int,
    slugify,
    stamp_now,
)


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
