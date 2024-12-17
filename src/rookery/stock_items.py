"""Stock items: what the centre keeps, before batches and movements.

Quantities everywhere in stock are integer milli-units of the item's
stated unit (500 means half a gram, half a millilitre, half a tablet),
so partial issues never need floating point.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime

from rookery.records import DictRecord
from rookery.slug_entities import SlugEntity
from rookery.store import Store
from rookery.validation import (
    require_actor,
    require_choice,
    require_name,
    require_non_negative_int,
    slugify,
)

STOCK_KINDS = ("food", "medicine", "consumable")
STOCK_UNITS = ("gram", "millilitre", "tablet", "item")


@dataclass(frozen=True)
class StockItem(DictRecord):
    id: int
    slug: str
    name: str
    kind: str
    unit: str
    reorder_threshold_milli: int
    created_at: str
    updated_at: str


STOCK_ITEMS = SlugEntity(
    table="stock_items", label="stock item", entity="stock_item", record_type=StockItem
)


def create_stock_item(
    store: Store,
    *,
    actor: str,
    name: str,
    kind: str,
    unit: str,
    reorder_threshold_milli: int = 0,
    now: datetime | None = None,
) -> StockItem:
    actor = require_actor(actor)
    name = require_name(name)
    require_choice(kind, STOCK_KINDS, field="kind")
    require_choice(unit, STOCK_UNITS, field="unit")
    require_non_negative_int(reorder_threshold_milli, field="reorder_threshold_milli")
    slug = slugify(name)
    values = {
        "slug": slug,
        "name": name,
        "kind": kind,
        "unit": unit,
        "reorder_threshold_milli": reorder_threshold_milli,
    }
    return STOCK_ITEMS.create(store, actor=actor, slug=slug, values=values, now=now)


def get_stock_item(store: Store, slug: str) -> StockItem:
    return STOCK_ITEMS.get(store, slug)


def require_stock_item_id(conn: sqlite3.Connection, slug: str) -> int:
    """Resolve an item slug inside a write transaction, or refuse."""
    return STOCK_ITEMS.require_id(conn, slug)


def list_stock_items(store: Store, *, kind: str | None = None) -> list[StockItem]:
    if kind is not None:
        require_choice(kind, STOCK_KINDS, field="kind")
    return STOCK_ITEMS.list_filtered(store, kind=kind)
