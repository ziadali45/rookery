"""Membership tiers: exact price, duration bounds, ordering."""

from __future__ import annotations

import pytest

from rookery.errors import ConflictError, InvalidInputError
from rookery.membership_tiers import create_tier, list_tiers
from rookery.store import Store


def test_create_and_list_tiers(store: Store) -> None:
    create_tier(store, actor="ada", name="Patron", price_cents=12000, duration_days=365)
    create_tier(store, actor="ada", name="Friend", price_cents=3000, duration_days=365)
    assert [tier.slug for tier in list_tiers(store)] == ["friend", "patron"]


def test_tier_refusals(store: Store) -> None:
    create_tier(store, actor="ada", name="Friend", price_cents=3000, duration_days=365)
    with pytest.raises(ConflictError):
        create_tier(store, actor="ada", name="Friend", price_cents=1, duration_days=1)
    with pytest.raises(InvalidInputError):
        create_tier(store, actor="ada", name="Free", price_cents=-1, duration_days=30)
    with pytest.raises(InvalidInputError):
        create_tier(store, actor="ada", name="Free", price_cents=0, duration_days=0)
