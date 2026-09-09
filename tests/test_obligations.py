"""Obligations open, list by owner, and close once."""

from __future__ import annotations

from datetime import date

import pytest

from rookery.errors import StateTransitionError
from rookery.obligations import (
    close_obligation,
    create_obligation,
    list_obligations,
    overdue_obligations,
)
from rookery.store import Store


def test_obligation_lifecycle(store: Store) -> None:
    obligation = create_obligation(
        store,
        actor="ada",
        title="Annual permit return",
        owner="ada",
        due_on=date(2027, 1, 31),
        recurrence="annual",
    )
    assert obligation.slug == "annual-permit-return"
    assert [o.slug for o in list_obligations(store, owner="ada")] == [obligation.slug]
    assert overdue_obligations(store, as_of=date(2027, 1, 1)) == []
    assert [o.slug for o in overdue_obligations(store, as_of=date(2027, 2, 1))] == [obligation.slug]
    done = close_obligation(
        store,
        actor="ada",
        slug=obligation.slug,
        new_status="done",
        completed_on=date(2027, 1, 15),
    )
    assert done.completed_on == "2027-01-15"
    with pytest.raises(StateTransitionError):
        close_obligation(
            store,
            actor="ada",
            slug=obligation.slug,
            new_status="waived",
            completed_on=date(2027, 1, 16),
        )
