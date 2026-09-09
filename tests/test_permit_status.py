"""Permit suspension, reinstatement, and revocation rules."""

from __future__ import annotations

from datetime import date

import pytest

from helpers_permits import make_permit
from rookery.errors import InvalidInputError, StateTransitionError
from rookery.permit_status import change_permit_status
from rookery.permits import get_permit
from rookery.store import Store


def test_suspend_and_reinstate(store: Store) -> None:
    permit = make_permit(store)
    suspended = change_permit_status(
        store, actor="ada", slug=permit.slug, new_status="suspended", reason="inspection pending"
    )
    assert suspended.validity == "suspended"
    assert suspended.status_reason == "inspection pending"
    active = change_permit_status(store, actor="ada", slug=permit.slug, new_status="active")
    assert active.status_reason == ""
    assert get_permit(store, permit.slug, as_of=date(2026, 6, 1)).validity == "valid"


def test_reason_required_and_revoked_is_terminal(store: Store) -> None:
    permit = make_permit(store)
    with pytest.raises(InvalidInputError, match="reason"):
        change_permit_status(store, actor="ada", slug=permit.slug, new_status="revoked")
    with pytest.raises(StateTransitionError, match="already active"):
        change_permit_status(store, actor="ada", slug=permit.slug, new_status="active")
    change_permit_status(
        store, actor="ada", slug=permit.slug, new_status="revoked", reason="conditions breached"
    )
    with pytest.raises(StateTransitionError, match="cannot move"):
        change_permit_status(store, actor="ada", slug=permit.slug, new_status="active")
