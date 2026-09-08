"""Retention holds."""

from datetime import date

import pytest

from helpers_retention import make_policy
from rookery.errors import StateTransitionError
from rookery.retention_holds import active_hold_count, list_holds, place_hold, release_hold
from rookery.store import Store


def test_hold_place_and_release(store: Store) -> None:
    policy = make_policy(store)
    hold = place_hold(
        store,
        actor="ada",
        policy_slug=policy.slug,
        reason="audit request",
        placed_on=date(2027, 1, 5),
    )
    assert active_hold_count(store, policy.slug) == 1
    released = release_hold(store, actor="bea", hold_id=hold.id, released_on=date(2027, 2, 1))
    assert released.released_by == "bea"
    assert active_hold_count(store, policy.slug) == 0
    assert len(list_holds(store, policy_slug=policy.slug)) == 1
    with pytest.raises(StateTransitionError, match="already released"):
        release_hold(store, actor="bea", hold_id=hold.id, released_on=date(2027, 2, 2))
