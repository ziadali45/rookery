"""Talks: scheduling with speaker clash protection."""

from __future__ import annotations

from datetime import date

import pytest

from helpers_education import education_store, make_talk
from rookery.errors import ConflictError
from rookery.store import Store
from rookery.talks import list_talks, transition_talk


def test_schedule_talk(store: Store) -> None:
    education_store(store)
    talk = make_talk(store)
    assert talk.status == "scheduled"
    assert [row.id for row in list_talks(store)] == [talk.id]
    with pytest.raises(ConflictError, match="already gives"):
        make_talk(store)


def test_deliver_and_cancel(store: Store) -> None:
    education_store(store)
    talk = make_talk(store)
    with pytest.raises(ConflictError, match="early"):
        transition_talk(
            store, actor="ada", talk_id=talk.id, new_status="delivered", on=date(2027, 1, 14)
        )
    delivered = transition_talk(
        store, actor="ada", talk_id=talk.id, new_status="delivered", on=date(2027, 1, 15)
    )
    assert delivered.status == "delivered"
    second = make_talk(store, talk_on=date(2027, 1, 16))
    cancelled = transition_talk(
        store, actor="ada", talk_id=second.id, new_status="cancelled", reason="speaker ill"
    )
    assert cancelled.cancel_reason == "speaker ill"
