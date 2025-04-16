"""Permit renewal extends validity and keeps history."""

from __future__ import annotations

from datetime import date

import pytest

from helpers_permits import make_permit
from rookery.errors import InvalidInputError, StateTransitionError
from rookery.permit_renewals import list_renewals, renew_permit
from rookery.permit_status import change_permit_status
from rookery.store import Store


def test_renew_extends_and_records(store: Store) -> None:
    permit = make_permit(store)
    renewed = renew_permit(
        store,
        actor="ada",
        slug=permit.slug,
        renewed_on=date(2026, 12, 1),
        new_expires_on=date(2028, 1, 1),
        reference="WA-2028",
    )
    assert renewed.expires_on == "2028-01-01"
    history = list_renewals(store, permit.slug)
    assert [(r.previous_expires_on, r.new_expires_on, r.reference) for r in history] == [
        ("2027-01-01", "2028-01-01", "WA-2028")
    ]


def test_renew_refuses_shortening_and_revoked(store: Store) -> None:
    permit = make_permit(store)
    with pytest.raises(InvalidInputError, match="must be after"):
        renew_permit(
            store,
            actor="ada",
            slug=permit.slug,
            renewed_on=date(2026, 6, 1),
            new_expires_on=date(2026, 12, 1),
        )
    change_permit_status(
        store, actor="ada", slug=permit.slug, new_status="revoked", reason="breach"
    )
    with pytest.raises(StateTransitionError, match="revoked"):
        renew_permit(
            store,
            actor="ada",
            slug=permit.slug,
            renewed_on=date(2026, 6, 1),
            new_expires_on=date(2028, 1, 1),
        )
