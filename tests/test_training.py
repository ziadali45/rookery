"""Training: courses, sessions, enrolments, attendance, hours."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from helpers import make_person, qualify_person
from rookery.enrolments import cancel_enrolment, enrol, get_enrolment
from rookery.errors import ConflictError, InvalidInputError, PermissionRuleError
from rookery.people import is_qualified_on
from rookery.store import Store
from rookery.training import create_course, list_courses, schedule_session
from rookery.training_completion import cancel_session, complete_session
from rookery.volunteer_hours import log_volunteer_hours, volunteer_recognition

START = datetime(2026, 12, 29, 9, 0, tzinfo=timezone.utc)
END = datetime(2026, 12, 29, 12, 0, tzinfo=timezone.utc)


def test_course_with_qualification_grant(store: Store) -> None:
    course = create_course(
        store,
        actor="ada",
        title="Medication Handling",
        qualification_kind="medication",
        validity_days=365,
    )
    assert course.slug == "medication-handling"
    assert [row.slug for row in list_courses(store)] == ["medication-handling"]
    with pytest.raises(ConflictError, match="already exists"):
        create_course(store, actor="ada", title="Medication Handling")


def test_course_grant_fields_must_pair(store: Store) -> None:
    with pytest.raises(InvalidInputError, match="together"):
        create_course(store, actor="ada", title="First Aid", qualification_kind="first-aid")
    with pytest.raises(InvalidInputError, match="validity_days"):
        create_course(
            store,
            actor="ada",
            title="First Aid",
            qualification_kind="first-aid",
            validity_days=0,
        )
    plain = create_course(store, actor="ada", title="Centre Orientation")
    assert plain.qualification_kind is None


def _course(store: Store) -> None:
    create_course(
        store,
        actor="ada",
        title="Medication Handling",
        qualification_kind="medication",
        validity_days=365,
    )


def test_session_needs_qualified_trainer(store: Store) -> None:
    _course(store)
    make_person(store)
    with pytest.raises(PermissionRuleError, match="must hold medication"):
        schedule_session(
            store,
            actor="ada",
            code="med-2026-12",
            course_slug="medication-handling",
            trainer_slug="vera-vet",
            starts_at=START,
            ends_at=END,
            capacity=8,
        )
    qualify_person(store)
    session = schedule_session(
        store,
        actor="ada",
        code="med-2026-12",
        course_slug="medication-handling",
        trainer_slug="vera-vet",
        starts_at=START,
        ends_at=END,
        capacity=8,
    )
    assert session.status == "scheduled"
    with pytest.raises(ConflictError, match="already teaches"):
        schedule_session(
            store,
            actor="ada",
            code="med-2026-12b",
            course_slug="medication-handling",
            trainer_slug="vera-vet",
            starts_at=START,
            ends_at=END,
            capacity=8,
        )


def _session(store: Store, capacity: int = 1) -> None:
    _course(store)
    make_person(store)
    qualify_person(store)
    schedule_session(
        store,
        actor="ada",
        code="med-2026-12",
        course_slug="medication-handling",
        trainer_slug="vera-vet",
        starts_at=START,
        ends_at=END,
        capacity=capacity,
    )
    make_person(store, name="Ken Keeper", email="ken@example.org", role="keeper")
    make_person(store, name="Vol Unteer", email="vol@example.org", role="volunteer")


def test_enrolment_waitlists_when_full(store: Store) -> None:
    _session(store, capacity=1)
    first = enrol(store, actor="ada", session_code="med-2026-12", person_slug="ken-keeper")
    second = enrol(store, actor="ada", session_code="med-2026-12", person_slug="vol-unteer")
    assert first.status == "enrolled"
    assert second.status == "waitlisted"
    with pytest.raises(ConflictError, match="already enrolled"):
        enrol(store, actor="ada", session_code="med-2026-12", person_slug="ken-keeper")


def test_cancellation_promotes_waitlist(store: Store) -> None:
    _session(store, capacity=1)
    enrol(store, actor="ada", session_code="med-2026-12", person_slug="ken-keeper")
    enrol(store, actor="ada", session_code="med-2026-12", person_slug="vol-unteer")
    cancelled = cancel_enrolment(
        store, actor="ada", session_code="med-2026-12", person_slug="ken-keeper"
    )
    assert cancelled.status == "cancelled"
    assert get_enrolment(store, "med-2026-12", "vol-unteer").status == "enrolled"
    again = enrol(store, actor="ada", session_code="med-2026-12", person_slug="ken-keeper")
    assert again.status == "waitlisted"


def test_completion_grants_only_present_learners(store: Store) -> None:
    _session(store, capacity=2)
    enrol(store, actor="ada", session_code="med-2026-12", person_slug="ken-keeper")
    enrol(store, actor="ada", session_code="med-2026-12", person_slug="vol-unteer")
    with pytest.raises(InvalidInputError, match="attendance missing"):
        complete_session(
            store,
            actor="ada",
            session_code="med-2026-12",
            attendance={"ken-keeper": True},
            now=END,
        )
    result = complete_session(
        store,
        actor="ada",
        session_code="med-2026-12",
        attendance={"ken-keeper": True, "vol-unteer": False},
        now=END,
    )
    assert (result.present, result.absent, result.qualifications_granted) == (1, 1, 1)
    assert is_qualified_on(store, "ken-keeper", "medication", END.date())
    assert not is_qualified_on(store, "vol-unteer", "medication", END.date())
    with pytest.raises(ConflictError, match="completed"):
        cancel_session(store, actor="ada", session_code="med-2026-12", reason="late")


def test_volunteer_hours_and_recognition(store: Store) -> None:
    make_person(store, name="Vol Unteer", email="vol@example.org", role="volunteer")
    logged = log_volunteer_hours(
        store,
        actor="ada",
        person_slug="vol-unteer",
        worked_on=START.date(),
        minutes=960,
        activity="aviary cleaning",
        now=END,
    )
    assert logged.minutes == 960
    with pytest.raises(InvalidInputError, match="exceed"):
        log_volunteer_hours(
            store,
            actor="ada",
            person_slug="vol-unteer",
            worked_on=START.date(),
            minutes=1,
            activity="extra",
            now=END,
        )
    rows = volunteer_recognition(store)
    assert rows[0].total_hours == 16
    assert rows[0].threshold_hours is None
    assert rows[0].next_threshold_hours == 50
