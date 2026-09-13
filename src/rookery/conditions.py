"""Conditions: the disease catalogue and its isolation protocols.

Each condition declares the protocol every diagnosis follows: how
long isolation lasts, what PPE handling needs, how many consecutive
negative clearance tests end it, and how many confirmed cases in a
window count as an outbreak. Declaring it once here keeps those
numbers out of operator memory and per-diagnosis improvisation.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime

from rookery.records import DictRecord
from rookery.slug_entities import SlugEntity
from rookery.store import Store
from rookery.validation import require_choice, require_optional_choice, require_range

CATEGORIES = ("bacterial", "viral", "fungal", "parasitic", "other")
PPE_LEVELS = ("standard", "enhanced", "full")


@dataclass(frozen=True)
class Condition(DictRecord):
    id: int
    slug: str
    name: str
    category: str
    notifiable: bool
    isolation_days: int
    ppe_level: str
    clearance_negatives: int
    outbreak_threshold: int
    created_at: str
    updated_at: str


CONDITIONS = SlugEntity(
    table="conditions", label="condition", entity="condition", record_type=Condition
)


def create_condition(
    store: Store,
    *,
    actor: str,
    name: str,
    category: str,
    isolation_days: int,
    ppe_level: str = "standard",
    clearance_negatives: int = 1,
    outbreak_threshold: int = 3,
    notifiable: bool = False,
    now: datetime | None = None,
) -> Condition:
    require_choice(category, CATEGORIES, field="category")
    require_choice(ppe_level, PPE_LEVELS, field="ppe_level")
    require_range(isolation_days, field="isolation_days", low=0, high=365)
    require_range(clearance_negatives, field="clearance_negatives", low=0, high=10)
    require_range(outbreak_threshold, field="outbreak_threshold", low=2, high=100)
    values = {
        "category": category,
        "notifiable": int(notifiable),
        "isolation_days": isolation_days,
        "ppe_level": ppe_level,
        "clearance_negatives": clearance_negatives,
        "outbreak_threshold": outbreak_threshold,
    }
    return CONDITIONS.create_named(store, actor=actor, name=name, values=values, now=now)


def get_condition(store: Store, slug: str) -> Condition:
    return CONDITIONS.get(store, slug)


def require_condition(conn: sqlite3.Connection, slug: str) -> sqlite3.Row:
    return CONDITIONS.require_row(conn, slug)


def list_conditions(store: Store, *, category: str | None = None) -> list[Condition]:
    require_optional_choice(category, CATEGORIES, field="category")
    return CONDITIONS.list_filtered(store, category=category)
