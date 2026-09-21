"""Stock batches: dated lots of an item, received into the centre.

A batch carries its received quantity, expiry date, and unit cost.
Its current balance is never stored: it is the sum of the append-only
movements against the batch, so the ledger and the balance cannot
disagree. Receiving a batch writes the batch, its ``receive``
movement, and the audit entry in one transaction.
"""

from __future__ import annotations

import sqlite3
from dataclasses import asdict, dataclass
from datetime import date, datetime, timezone

from rookery.errors import ConflictError, InvalidInputError, NotFoundError
from rookery.records import row_record
from rookery.stock_items import require_stock_item_id
from rookery.store import Store
from rookery.validation import (
    format_timestamp,
    require_actor,
    require_name,
    require_non_negative_int,
    require_positive_int,
)

# Balance is derived from movements in the same query that reads the
# batch, grouped so listing batches never becomes a query per batch.
_SELECT = (
    "SELECT stock_batches.*, stock_items.slug AS item_slug,"
    " COALESCE(SUM(stock_movements.delta_milli), 0) AS balance_milli"
    " FROM stock_batches"
    " JOIN stock_items ON stock_items.id = stock_batches.item_id"
    " LEFT JOIN stock_movements ON stock_movements.batch_id = stock_batches.id"
)
_GROUP = " GROUP BY stock_batches.id"


@dataclass(frozen=True)
class StockBatch:
    id: int
    item_id: int
    item_slug: str
    lot_code: str
    quantity_milli: int
    balance_milli: int
    received_on: str
    expiry_on: str
    unit_cost_cents: int
    supplier: str
    created_at: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    def is_expired_on(self, day: date) -> bool:
        """Expired once the expiry date has passed; that day still counts."""
        return day > date.fromisoformat(self.expiry_on)


def receive_batch(
    store: Store,
    *,
    actor: str,
    item_slug: str,
    lot_code: str,
    quantity_milli: int,
    received_on: date,
    expiry_on: date,
    unit_cost_cents: int,
    supplier: str = "",
    now: datetime | None = None,
) -> StockBatch:
    actor = require_actor(actor)
    lot_code = require_name(lot_code, field="lot_code")
    require_positive_int(quantity_milli, field="quantity_milli")
    require_non_negative_int(unit_cost_cents, field="unit_cost_cents")
    if expiry_on <= received_on:
        raise InvalidInputError(f"expiry_on {expiry_on} must be after received_on {received_on}")
    stamp = format_timestamp(now if now is not None else datetime.now(timezone.utc))
    with store.transaction() as conn:
        item_id = require_stock_item_id(conn, item_slug)
        duplicate = conn.execute(
            "SELECT id FROM stock_batches WHERE item_id = ? AND lot_code = ?",
            (item_id, lot_code),
        ).fetchone()
        if duplicate is not None:
            raise ConflictError(f"lot {lot_code} already exists for item {item_slug}")
        cursor = conn.execute(
            "INSERT INTO stock_batches"
            " (item_id, lot_code, quantity_milli, received_on, expiry_on,"
            "  unit_cost_cents, supplier, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                item_id,
                lot_code,
                quantity_milli,
                received_on.isoformat(),
                expiry_on.isoformat(),
                unit_cost_cents,
                supplier.strip(),
                stamp,
            ),
        )
        batch_id = int(cursor.lastrowid or 0)
        record_movement(
            conn,
            batch_id=batch_id,
            kind="receive",
            delta_milli=quantity_milli,
            reason="",
            actor=actor,
            patient_id=None,
            occurred_on=received_on,
            stamp=stamp,
        )
        store.audit(
            actor=actor,
            action="receive",
            entity="stock_batch",
            entity_id=f"{item_slug}:{lot_code}",
            detail=f"{quantity_milli} milli-units, expires {expiry_on}",
            now=now,
        )
    return get_batch(store, batch_id)


def record_movement(
    conn: sqlite3.Connection,
    *,
    batch_id: int,
    kind: str,
    delta_milli: int,
    reason: str,
    actor: str,
    patient_id: int | None,
    occurred_on: date,
    stamp: str,
) -> int:
    """Append one movement; callers own the surrounding transaction."""
    cursor = conn.execute(
        "INSERT INTO stock_movements"
        " (batch_id, kind, delta_milli, reason, actor, patient_id, occurred_on, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (batch_id, kind, delta_milli, reason, actor, patient_id, occurred_on.isoformat(), stamp),
    )
    return int(cursor.lastrowid or 0)


def get_batch(store: Store, batch_id: int) -> StockBatch:
    row = store.connection.execute(
        f"{_SELECT} WHERE stock_batches.id = ?{_GROUP}", (batch_id,)
    ).fetchone()
    if row is None:
        raise NotFoundError(f"no such stock batch: {batch_id}")
    return row_record(StockBatch, row)


def list_batches(store: Store, *, item_slug: str | None = None) -> list[StockBatch]:
    rows = store.connection.execute(
        f"{_SELECT} WHERE (? IS NULL OR stock_items.slug = ?){_GROUP}"
        " ORDER BY stock_batches.expiry_on, stock_batches.received_on, stock_batches.id",
        (item_slug, item_slug),
    ).fetchall()
    return [row_record(StockBatch, row) for row in rows]
