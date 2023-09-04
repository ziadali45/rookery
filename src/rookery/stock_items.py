"""Stock items: what the centre keeps, before batches and movements.

Quantities everywhere in stock are integer milli-units of the item's
stated unit (500 means half a gram, half a millilitre, half a tablet),
so partial issues never need floating point.
"""

from __future__ import annotations

import sqlite3
from dataclasses import asdict, dataclass
from datetime import datetime, timezone

from rookery.errors import ConflictError, NotFoundError
from rookery.store import Store
from rookery.validation import (
    format_timestamp,
    require_actor,
    require_choice,
    require_name,
    require_non_negative_int,
    slugify,
)

STOCK_KINDS = ("food", "medicine", "consumable")
STOCK_UNITS = ("gram", "millilitre", "tablet", "item")


@dataclass(frozen=True)
class StockItem:
    id: int
    slug: str
    name: str
    kind: str
    unit: str
    reorder_threshold_milli: int
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def _from_row(row: sqlite3.Row) -> StockItem:
    return StockItem(
        id=int(row["id"]),
        slug=str(row["slug"]),
        name=str(row["name"]),
        kind=str(row["kind"]),
        unit=str(row["unit"]),
        reorder_threshold_milli=int(row["reorder_threshold_milli"]),
        created_at=str(row["created_at"]),
        updated_at=str(row["updated_at"]),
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
    stamp = format_timestamp(now if now is not None else datetime.now(timezone.utc))
    with store.transaction() as conn:
        if conn.execute("SELECT id FROM stock_items WHERE slug = ?", (slug,)).fetchone():
            raise ConflictError(f"stock item already exists: {slug}")
        conn.execute(
            "INSERT INTO stock_items"
            " (slug, name, kind, unit, reorder_threshold_milli, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (slug, name, kind, unit, reorder_threshold_milli, stamp, stamp),
        )
        store.audit(actor=actor, action="create", entity="stock_item", entity_id=slug, now=now)
    return get_stock_item(store, slug)


def get_stock_item(store: Store, slug: str) -> StockItem:
    row = store.connection.execute("SELECT * FROM stock_items WHERE slug = ?", (slug,)).fetchone()
    if row is None:
        raise NotFoundError(f"no such stock item: {slug}")
    return _from_row(row)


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
    return [_from_row(row) for row in rows]
