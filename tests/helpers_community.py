"""Community seed helpers: one tier, one member, one open day."""

from __future__ import annotations

from datetime import date, datetime, timezone

from helpers_clinical import invoke
from rookery.events import book_event, create_event
from rookery.members import join_member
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
BOOK = {
    "actor": "ada",
    "event_slug": "open-day",
    "name": "Mina Guest",
    "email": "mina@example.org",
    "seats": 2,
}


def member_store(store: Store) -> Store:
    create_tier(store, actor="ada", name="Friend", price_cents=3000, duration_days=365)
    invoke(join_member, store, JOIN, {})
    return store


def event_bookings(store: Store) -> tuple[object, object]:
    create_event(
        store,
        actor="ada",
        title="Open Day",
        starts_at=datetime(2027, 1, 10, tzinfo=timezone.utc),
        capacity=3,
    )
    first = invoke(book_event, store, BOOK, {})
    second = invoke(book_event, store, BOOK, {"name": "Omar Guest", "email": "omar@example.org"})
    return first, second
