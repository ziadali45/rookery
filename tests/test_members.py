"""Joining: first period derivation, email and receipt rules."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rookery.donations import record_donation
from rookery.errors import ConflictError, NotFoundError
from rookery.members import join_member, list_periods
from rookery.membership_tiers import create_tier
from rookery.store import Store

NOW = datetime(2026, 12, 22, tzinfo=timezone.utc)


@pytest.fixture()
def member_store(store: Store) -> Store:
    create_tier(store, actor="ada", name="Friend", price_cents=3000, duration_days=365)
    return store


def _join(store: Store, **overrides: object) -> object:
    values: dict[str, object] = {
        "actor": "ada",
        "name": "Mina Member",
        "email": "mina@example.org",
        "tier_slug": "friend",
        "starts_on": date(2026, 12, 22),
        "now": NOW,
    }
    values.update(overrides)
    return join_member(store, **values)  # type: ignore[arg-type]


def test_join_creates_first_period(member_store: Store) -> None:
    period = _join(member_store)
    assert period.member_slug == "mina-member"  # type: ignore[attr-defined]
    assert period.ends_on == "2027-12-22"  # type: ignore[attr-defined]
    assert period.amount_cents == 3000  # type: ignore[attr-defined]
    assert len(list_periods(member_store, "mina-member")) == 1


def test_join_with_donation_receipt(member_store: Store) -> None:
    record_donation(
        member_store,
        actor="ada",
        receipt_code="rcpt-1",
        amount_cents=3000,
        method="card",
        donated_on=date(2026, 12, 22),
    )
    period = _join(member_store, donation_receipt="rcpt-1")
    assert period.donation_receipt == "rcpt-1"  # type: ignore[attr-defined]
    with pytest.raises(NotFoundError):
        _join(member_store, name="Other Person", email="o@example.org", donation_receipt="ghost")


def test_join_refusals(member_store: Store) -> None:
    _join(member_store)
    with pytest.raises(ConflictError):
        _join(member_store, name="Mina Other")
    with pytest.raises(NotFoundError):
        _join(member_store, name="New Person", email="n@example.org", tier_slug="ghost")
