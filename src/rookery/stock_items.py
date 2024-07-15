"""Stock items: what the centre keeps, before batches and movements.

Quantities everywhere in stock are integer milli-units of the item's
stated unit (500 means half a gram, half a millilitre, half a tablet),
so partial issues never need floating point.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime

from rookery.errors import NotFoundError
from rookery.records import DictRecord, row_record
from rookery.store import Store, create_slug_row, fetch_by_slug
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
    create_slug_row(
        store,
        "stock_items",
        slug,
        label="stock item",
        entity="stock_item",
        actor=actor,
        values=values,
        now=now,
    )
    return get_stock_item(store, slug)


def get_stock_item(store: Store, slug: str) -> StockItem:
    row = fetch_by_slug(store.connection, "stock_items", slug, label="stock item")
    return row_record(StockItem, row)


def require_stock_item_id(conn: sqlite3.Connection, slug: str) -> int:
    """Resolve an item slug inside a write transaction, or refuse."""
    row = conn.execute("SELECT id FROM stock_items WHERE slug = ?", (slug,)).fetchone()
    if row is None:
        raise NotFoundError(f"no such stock item: {slug}")
    return int(row["id"])


def list_stock_items(store: Store, *, kind: str | None = None) -> list[StockItem]:
    if kind is not None:
        require_choice(kind, STOCK_KINDS, field="kind")
    rows = store.connection.execute(
        "SELECT * FROM stock_items WHERE (? IS NULL OR kind = ?) ORDER BY name, id",
        (kind, kind),
    ).fetchall()
    return [row_record(StockItem, row) for row in rows]
