"""Stock movements: issuing, wasting, and adjusting batch balances.

Movements are append-only and signed. An issue allocates FEFO — first
expiry, first out — across unexpired batches inside one transaction,
re-reading balances under the write lock so two issuers cannot both
spend the last of a batch. Insufficient unexpired stock is an explicit
refusal: no partial issue is ever recorded quietly.
"""

from __future__ import annotations

import sqlite3
from dataclasses import asdict, dataclass
from datetime import date, datetime, timezone

from rookery.errors import ConflictError, NotFoundError
from rookery.patients import require_open_patient
from rookery.stock_batches import record_movement
from rookery.stock_items import require_stock_item_id
from rookery.store import Store
from rookery.validation import format_timestamp, require_actor, require_positive_int

MOVEMENT_KINDS = ("receive", "issue", "waste", "adjust")


@dataclass(frozen=True)
class StockMovement:
    id: int
    batch_id: int
    item_slug: str
    lot_code: str
    kind: str
    delta_milli: int
    reason: str
    actor: str
    patient_code: str | None
    occurred_on: str
    created_at: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class IssueAllocation:
    batch_id: int
    lot_code: str
    quantity_milli: int
    expiry_on: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class IssueResult:
    item_slug: str
    quantity_milli: int
    patient_code: str | None
    allocations: tuple[IssueAllocation, ...]

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def _batch_balance(conn: sqlite3.Connection, batch_id: int) -> int:
    row = conn.execute(
        "SELECT COALESCE(SUM(delta_milli), 0) AS balance FROM stock_movements WHERE batch_id = ?",
        (batch_id,),
    ).fetchone()
    return int(row["balance"])


def _require_batch(conn: sqlite3.Connection, batch_id: int) -> sqlite3.Row:
    row: sqlite3.Row | None = conn.execute(
        "SELECT stock_batches.*, stock_items.slug AS item_slug FROM stock_batches"
        " JOIN stock_items ON stock_items.id = stock_batches.item_id"
        " WHERE stock_batches.id = ?",
        (batch_id,),
    ).fetchone()
    if row is None:
        raise NotFoundError(f"no such stock batch: {batch_id}")
    return row


def issue_stock(
    store: Store,
    *,
    actor: str,
    item_slug: str,
    quantity_milli: int,
    occurred_on: date,
    patient_code: str | None = None,
    reason: str = "",
    now: datetime | None = None,
) -> IssueResult:
    actor = require_actor(actor)
    require_positive_int(quantity_milli, field="quantity_milli")
    stamp = format_timestamp(now if now is not None else datetime.now(timezone.utc))
    allocations: list[IssueAllocation] = []
    with store.transaction() as conn:
        item_id = require_stock_item_id(conn, item_slug)
        patient_id = (
            int(require_open_patient(conn, patient_code)["id"])
            if patient_code is not None
            else None
        )
        rows = conn.execute(
            "SELECT stock_batches.id AS batch_id, stock_batches.lot_code AS lot_code,"
            " stock_batches.expiry_on AS expiry_on,"
            " COALESCE(SUM(stock_movements.delta_milli), 0) AS balance_milli"
            " FROM stock_batches"
            " LEFT JOIN stock_movements ON stock_movements.batch_id = stock_batches.id"
            " WHERE stock_batches.item_id = ? AND stock_batches.expiry_on >= ?"
            " GROUP BY stock_batches.id"
            " HAVING balance_milli > 0"
            " ORDER BY stock_batches.expiry_on, stock_batches.received_on, stock_batches.id",
            (item_id, occurred_on.isoformat()),
        ).fetchall()
        available = sum(int(row["balance_milli"]) for row in rows)
        if available < quantity_milli:
            raise ConflictError(
                f"insufficient unexpired stock of {item_slug}:"
                f" {available} milli-units available, {quantity_milli} requested"
            )
        remaining = quantity_milli
        for row in rows:
            if remaining == 0:
                break
            take = min(remaining, int(row["balance_milli"]))
            record_movement(
                conn,
                batch_id=int(row["batch_id"]),
                kind="issue",
                delta_milli=-take,
                reason=reason.strip(),
                actor=actor,
                patient_id=patient_id,
                occurred_on=occurred_on,
                stamp=stamp,
            )
            allocations.append(
                IssueAllocation(
                    batch_id=int(row["batch_id"]),
                    lot_code=str(row["lot_code"]),
                    quantity_milli=take,
                    expiry_on=str(row["expiry_on"]),
                )
            )
            remaining -= take
        store.audit(
            actor=actor,
            action="issue",
            entity="stock_item",
            entity_id=item_slug,
            detail=f"{quantity_milli} milli-units FEFO across {len(allocations)} lot(s)",
            now=now,
        )
    return IssueResult(
        item_slug=item_slug,
        quantity_milli=quantity_milli,
        patient_code=patient_code,
        allocations=tuple(allocations),
    )
