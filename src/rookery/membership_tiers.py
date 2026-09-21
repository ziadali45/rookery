"""Membership tiers: price in exact cents, duration in days."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime

from rookery.records import DictRecord, list_records, row_record
from rookery.store import Store, create_slug_row, fetch_by_slug
from rookery.validation import (
    require_actor,
    require_name,
    require_non_negative_int,
    require_range,
    slugify,
)


@dataclass(frozen=True)
class MembershipTier(DictRecord):
    id: int
    slug: str
    name: str
    price_cents: int
    duration_days: int
    benefits: str
    created_at: str
    updated_at: str


def create_tier(
    store: Store,
    *,
    actor: str,
    name: str,
    price_cents: int,
    duration_days: int,
    benefits: str = "",
    now: datetime | None = None,
) -> MembershipTier:
    actor = require_actor(actor)
    name = require_name(name)
    require_non_negative_int(price_cents, field="price_cents")
    require_range(duration_days, field="duration_days", low=1, high=3650)
    slug = slugify(name)
    values = {
        "slug": slug,
        "name": name,
        "price_cents": price_cents,
        "duration_days": duration_days,
        "benefits": benefits.strip(),
    }
    create_slug_row(
        store,
        "membership_tiers",
        slug,
        label="membership tier",
        entity="membership_tier",
        actor=actor,
        values=values,
        now=now,
    )
    return get_tier(store, slug)


def get_tier(store: Store, slug: str) -> MembershipTier:
    row = fetch_by_slug(store.connection, "membership_tiers", slug, label="membership tier")
    return row_record(MembershipTier, row)


def require_tier(conn: sqlite3.Connection, slug: str) -> sqlite3.Row:
    return fetch_by_slug(conn, "membership_tiers", slug, label="membership tier")


def list_tiers(store: Store) -> list[MembershipTier]:
    return list_records(
        store.connection, MembershipTier, "SELECT * FROM membership_tiers ORDER BY price_cents, id"
    )
