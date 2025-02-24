"""Talks: scheduling with speaker clash protection."""

from __future__ import annotations

import pytest

from helpers_education import education_store, make_talk
from rookery.errors import ConflictError
from rookery.store import Store
from rookery.talks import list_talks


def test_schedule_talk(store: Store) -> None:
    education_store(store)
    talk = make_talk(store)
    assert talk.status == "scheduled"
    assert [row.id for row in list_talks(store)] == [talk.id]
    with pytest.raises(ConflictError, match="already gives"):
        make_talk(store)
