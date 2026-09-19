from datetime import date

import pytest

from helpers_partnerships import make_partner, make_referral
from rookery.errors import InvalidInputError, StateTransitionError
from rookery.partner_orgs import change_partner_status
from rookery.partner_referrals import change_referral_status, list_referrals
from rookery.store import Store


def test_referral_lifecycle_stamps_dates(store: Store) -> None:
    referral = make_referral(store)
    assert referral.status == "pending" and referral.species_slug == "red-kite"
    with pytest.raises(StateTransitionError):
        change_referral_status(
            store,
            actor="ada",
            referral_id=referral.id,
            new_status="completed",
            on=date(2026, 6, 2),
        )
    accepted = change_referral_status(
        store,
        actor="ada",
        referral_id=referral.id,
        new_status="accepted",
        on=date(2026, 6, 3),
    )
    assert accepted.decided_on == "2026-06-03" and accepted.completed_on is None
    completed = change_referral_status(
        store,
        actor="ada",
        referral_id=referral.id,
        new_status="completed",
        on=date(2026, 6, 20),
    )
    assert completed.completed_on == "2026-06-20"
    assert [row.id for row in list_referrals(store, direction="out")] == [referral.id]
    assert list_referrals(store, direction="in") == []


def test_referral_refusals(store: Store) -> None:
    with pytest.raises(InvalidInputError, match="patient or a species"):
        make_referral(store, species_slug=None)
    with pytest.raises(InvalidInputError, match="direction"):
        make_referral(store, direction="sideways")
    make_partner(store, name="Paused Partner", kind="charity")
    change_partner_status(store, actor="ada", slug="paused-partner", new_status="paused")
    with pytest.raises(StateTransitionError, match="not active"):
        make_referral(store, partner_slug="paused-partner")
    referral = make_referral(store)
    with pytest.raises(InvalidInputError, match="before referred_on"):
        change_referral_status(
            store,
            actor="ada",
            referral_id=referral.id,
            new_status="accepted",
            on=date(2026, 5, 1),
        )
