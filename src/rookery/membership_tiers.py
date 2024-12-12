"""Membership tiers: price in exact cents, duration in days."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime

from rookery.records import DictRecord
from rookery.slug_entities import SlugEntity
from rookery.store import Store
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


TIERS = SlugEntity(
    table="membership_tiers",
    label="membership tier",
    entity="membership_tier",
    record_type=MembershipTier,
    order_by="price_cents, id",
)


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
    return TIERS.create(store, actor=actor, slug=slug, values=values, now=now)


def get_tier(store: Store, slug: str) -> MembershipTier:
    return TIERS.get(store, slug)


def require_tier(conn: sqlite3.Connection, slug: str) -> sqlite3.Row:
    return TIERS.require_row(conn, slug)


def list_tiers(store: Store) -> list[MembershipTier]:
    return TIERS.list(store)
