"""Renewal stacking and derived member status."""

from __future__ import annotations

from datetime import date, datetime, timezone

from helpers_clinical import invoke
from rookery.members import join_member
from rookery.membership_renewals import member_statuses, renew_member
from rookery.membership_tiers import create_tier
from rookery.store import Store

NOW = datetime(2026, 12, 22, tzinfo=timezone.utc)
JOIN = {
    "actor": "ada",
    "name": "Mina Member",
    "email": "mina@example.org",
    "tier_slug": "friend",
    "starts_on": date(2026, 12, 22),
    "now": NOW,
}


def _seeded(store: Store) -> Store:
    create_tier(store, actor="ada", name="Friend", price_cents=3000, duration_days=365)
    invoke(join_member, store, JOIN, {})
    return store


def test_early_renewal_stacks(store: Store) -> None:
    _seeded(store)
    period = renew_member(
        store,
        actor="ada",
        member_slug="mina-member",
        tier_slug="friend",
        starts_on=date(2026, 12, 22),
        now=NOW,
    )
    assert period.starts_on == "2027-12-23"
    assert period.ends_on == "2028-12-22"


def test_member_statuses(store: Store) -> None:
    _seeded(store)
    current = member_statuses(store, as_of=date(2026, 12, 22))
    assert [(row.status, row.days_remaining) for row in current] == [("current", 365)]
    expiring = member_statuses(store, as_of=date(2027, 12, 1))
    assert expiring[0].status == "expiring"
    lapsed = member_statuses(store, as_of=date(2028, 1, 1))
    assert lapsed[0].status == "lapsed"
