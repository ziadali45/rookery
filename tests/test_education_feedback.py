"""Feedback only for finished education sessions."""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

import pytest

from helpers_education import education_store, make_talk, make_visit
from rookery.education_feedback import list_feedback, record_feedback
from rookery.errors import ConflictError, InvalidInputError
from rookery.school_visits import transition_visit
from rookery.store import Store
from rookery.talks import transition_talk

ON = date(2027, 1, 15)
NOW = datetime(2027, 1, 16, tzinfo=timezone.utc)


def record(store: Store, **kwargs: Any) -> Any:
    return record_feedback(store, actor="ada", recorded_on=ON, now=NOW, **kwargs)


def test_feedback_for_completed_visit_and_delivered_talk(store: Store) -> None:
    education_store(store)
    visit = make_visit(store)
    with pytest.raises(ConflictError):
        record(store, visit_id=visit.id, score=5)
    transition_visit(store, actor="ada", visit_id=visit.id, new_status="confirmed")
    transition_visit(store, actor="ada", visit_id=visit.id, new_status="completed", on=ON)
    feedback = record(store, visit_id=visit.id, score=5, comment="great")
    assert feedback.score == 5
    talk = make_talk(store)
    transition_talk(store, actor="ada", talk_id=talk.id, new_status="delivered", on=ON)
    record(store, talk_id=talk.id, score=4)
    assert len(list_feedback(store)) == 2
    assert len(list_feedback(store, visit_id=visit.id)) == 1
    with pytest.raises(InvalidInputError):
        record(store, score=3)
