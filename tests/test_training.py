"""Training: courses, sessions, enrolments, attendance, hours."""

from __future__ import annotations

import pytest

from rookery.errors import ConflictError, InvalidInputError
from rookery.store import Store
from rookery.training import create_course, list_courses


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
