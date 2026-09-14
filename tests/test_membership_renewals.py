"""Renewal stacking and derived member status."""

from __future__ import annotations

from datetime import date

from helpers_community import NOW, member_store
from rookery.membership_renewals import member_statuses, renew_member
from rookery.store import Store


def test_early_renewal_stacks(store: Store) -> None:
    member_store(store)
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
    member_store(store)
    current = member_statuses(store, as_of=date(2026, 12, 22))
    assert [(row.status, row.days_remaining) for row in current] == [("current", 365)]
    assert member_statuses(store, as_of=date(2027, 12, 1))[0].status == "expiring"
    assert member_statuses(store, as_of=date(2028, 1, 1))[0].status == "lapsed"
