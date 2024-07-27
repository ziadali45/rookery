"""Joining: first period derivation, email and receipt rules."""

from __future__ import annotations

from datetime import date

import pytest

from helpers_clinical import invoke
from helpers_community import JOIN
from rookery.donations import record_donation
from rookery.errors import ConflictError, NotFoundError
from rookery.members import join_member, list_periods
from rookery.membership_tiers import create_tier
from rookery.store import Store


@pytest.fixture()
def tier_store(store: Store) -> Store:
    create_tier(store, actor="ada", name="Friend", price_cents=3000, duration_days=365)
    return store


def test_join_creates_first_period(tier_store: Store) -> None:
    period = invoke(join_member, tier_store, JOIN, {})
    assert period.member_slug == "mina-member"  # type: ignore[attr-defined]
    assert period.ends_on == "2027-12-22"  # type: ignore[attr-defined]
    assert period.amount_cents == 3000  # type: ignore[attr-defined]
    assert len(list_periods(tier_store, "mina-member")) == 1


def test_join_with_donation_receipt(tier_store: Store) -> None:
    record_donation(
        tier_store,
        actor="ada",
        receipt_code="rcpt-1",
        amount_cents=3000,
        method="card",
        donated_on=date(2026, 12, 22),
    )
    period = invoke(join_member, tier_store, JOIN, {"donation_receipt": "rcpt-1"})
    assert period.donation_receipt == "rcpt-1"  # type: ignore[attr-defined]
    with pytest.raises(NotFoundError):
        invoke(
            join_member,
            tier_store,
            JOIN,
            {"name": "Other Person", "email": "o@example.org", "donation_receipt": "ghost"},
        )


def test_join_refusals(tier_store: Store) -> None:
    invoke(join_member, tier_store, JOIN, {})
    with pytest.raises(ConflictError):
        invoke(join_member, tier_store, JOIN, {"name": "Mina Other"})
    with pytest.raises(NotFoundError):
        invoke(
            join_member,
            tier_store,
            JOIN,
            {"name": "New Person", "email": "n@example.org", "tier_slug": "ghost"},
        )
