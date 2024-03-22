"""Session completion: attendance first, qualification second.

Completion requires an explicit present/absent mark for every enrolled
learner — nobody is silently assumed present — and only present
learners on a granting course receive the dated qualification.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta

from rookery.errors import ConflictError, InvalidInputError, NotFoundError
from rookery.people import grant_qualification
from rookery.records import DictRecord
from rookery.store import Store, insert_row
from rookery.training import CourseSession, get_session
from rookery.validation import current_moment, require_actor, stamp_now


@dataclass(frozen=True)
class CompletionResult(DictRecord):
    session_code: str
    status: str
    present: int
    absent: int
    qualifications_granted: int


def complete_session(
    store: Store,
    *,
    actor: str,
    session_code: str,
    attendance: Mapping[str, bool],
    now: datetime | None = None,
) -> CompletionResult:
    actor = require_actor(actor)
    moment = current_moment(now)
    session = get_session(store, session_code)
    if session.status != "scheduled":
        raise ConflictError(f"session {session_code} is {session.status}")
    if moment < datetime.fromisoformat(session.starts_at.replace("Z", "+00:00")):
        raise InvalidInputError(f"session {session_code} has not started yet")
    with store.transaction() as conn:
        learners = conn.execute(
            "SELECT enrolments.id, people.slug AS slug FROM enrolments"
            " JOIN course_sessions ON course_sessions.id = enrolments.session_id"
            " JOIN people ON people.id = enrolments.person_id"
            " WHERE course_sessions.code = ? AND enrolments.status = 'enrolled'"
            " ORDER BY people.slug",
            (session_code,),
        ).fetchall()
        enrolled = {str(row["slug"]): int(row["id"]) for row in learners}
        missing = sorted(set(enrolled) - set(attendance))
        extra = sorted(set(attendance) - set(enrolled))
        if missing:
            raise InvalidInputError(f"attendance missing for: {', '.join(missing)}")
        if extra:
            raise InvalidInputError(f"attendance for non-enrolled: {', '.join(extra)}")
        stamp = stamp_now(now)
        for slug, enrolment_id in enrolled.items():
            insert_row(
                conn,
                "attendance_records",
                {
                    "enrolment_id": enrolment_id,
                    "present": int(attendance[slug]),
                    "recorded_by": actor,
                    "recorded_at": stamp,
                },
            )
        conn.execute(
            "UPDATE course_sessions SET status = 'completed', updated_at = ? WHERE code = ?",
            (stamp, session_code),
        )
        course = conn.execute(
            "SELECT courses.qualification_kind, courses.validity_days FROM courses"
            " JOIN course_sessions ON course_sessions.course_id = courses.id"
            " WHERE course_sessions.code = ?",
            (session_code,),
        ).fetchone()
        granted = 0
        if course["qualification_kind"] is not None:
            issued = datetime.fromisoformat(session.ends_at.replace("Z", "+00:00")).date()
            expires = issued + timedelta(days=int(course["validity_days"]))
            for slug in sorted(enrolled):
                if not attendance[slug]:
                    continue
                try:
                    grant_qualification(
                        store,
                        actor=actor,
                        person_slug=slug,
                        kind=str(course["qualification_kind"]),
                        issued_on=issued,
                        expires_on=expires,
                        now=now,
                    )
                except ConflictError:
                    continue  # already holds this exact grant; not a second one
                granted += 1
        present = sum(1 for value in attendance.values() if value)
        store.audit(
            actor=actor,
            action="complete",
            entity="course-session",
            entity_id=session_code,
            detail=f"present={present} granted={granted}",
            now=now,
        )
    return CompletionResult(
        session_code=session_code,
        status="completed",
        present=present,
        absent=len(attendance) - present,
        qualifications_granted=granted,
    )


def cancel_session(
    store: Store,
    *,
    actor: str,
    session_code: str,
    reason: str,
    now: datetime | None = None,
) -> CourseSession:
    actor = require_actor(actor)
    if not reason.strip():
        raise InvalidInputError("cancelling a session requires a reason")
    moment = stamp_now(now)
    with store.transaction() as conn:
        row = conn.execute(
            "SELECT status FROM course_sessions WHERE code = ?", (session_code,)
        ).fetchone()
        if row is None:
            raise NotFoundError(f"no such session: {session_code}")
        if str(row["status"]) != "scheduled":
            raise ConflictError(f"session {session_code} is {row['status']}")
        conn.execute(
            "UPDATE course_sessions SET status = 'cancelled', cancel_reason = ?,"
            " updated_at = ? WHERE code = ?",
            (reason.strip(), moment, session_code),
        )
        store.audit(
            actor=actor,
            action="cancel",
            entity="course-session",
            entity_id=session_code,
            detail=reason.strip(),
            now=now,
        )
    return get_session(store, session_code)
