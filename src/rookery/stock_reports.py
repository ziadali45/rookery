"""Stock reports: balances, expiry, low stock, and valuation.

Balances are derived from the append-only movements with grouped SQL —
never stored, never summed row by row in Python. "Usable" always means
unexpired on the stated reference date; the expiry day itself counts as
usable, matching issue allocation. Valuation rounds half-up to the
nearest cent per batch, then sums exact cents.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date, timedelta

from rookery.records import row_record
from rookery.store import Store
from rookery.validation import require_non_negative_int


@dataclass(frozen=True)
class ItemBalance:
    item_slug: str
    name: str
    kind: str
    unit: str
    balance_milli: int
    usable_milli: int
    expired_milli: int
    reorder_threshold_milli: int

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


_BALANCE_SELECT = (
    "SELECT stock_items.slug AS item_slug, stock_items.name AS name,"
    " stock_items.kind AS kind, stock_items.unit AS unit,"
    " COALESCE(SUM(stock_movements.delta_milli), 0) AS balance_milli,"
    " COALESCE(SUM(CASE WHEN stock_batches.expiry_on >= ?"
    " THEN stock_movements.delta_milli ELSE 0 END), 0) AS usable_milli,"
    " COALESCE(SUM(CASE WHEN stock_batches.expiry_on < ?"
    " THEN stock_movements.delta_milli ELSE 0 END), 0) AS expired_milli,"
    " stock_items.reorder_threshold_milli AS reorder_threshold_milli"
    " FROM stock_items"
    " LEFT JOIN stock_batches ON stock_batches.item_id = stock_items.id"
    " LEFT JOIN stock_movements ON stock_movements.batch_id = stock_batches.id"
)


def item_balances(store: Store, *, as_of: date) -> list[ItemBalance]:
    """Balance per item, split usable vs expired on ``as_of``."""
    rows = store.connection.execute(
        f"{_BALANCE_SELECT} GROUP BY stock_items.id ORDER BY stock_items.slug",
        (as_of.isoformat(), as_of.isoformat()),
    ).fetchall()
    return [row_record(ItemBalance, row) for row in rows]


@dataclass(frozen=True)
class ExpiryEntry:
    batch_id: int
    item_slug: str
    lot_code: str
    balance_milli: int
    expiry_on: str
    days_until_expiry: int
    status: str  # "expired" or "expiring"

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def expiry_report(store: Store, *, as_of: date, within_days: int = 30) -> list[ExpiryEntry]:
    """Batches with stock left that are expired or expire within N days."""
    require_non_negative_int(within_days, field="within_days")
    horizon = (as_of + timedelta(days=within_days)).isoformat()
    rows = store.connection.execute(
        "SELECT stock_batches.id AS batch_id, stock_items.slug AS item_slug,"
        " stock_batches.lot_code AS lot_code,"
        " COALESCE(SUM(stock_movements.delta_milli), 0) AS balance_milli,"
        " stock_batches.expiry_on AS expiry_on,"
        " CAST(julianday(stock_batches.expiry_on) - julianday(?) AS INTEGER)"
        " AS days_until_expiry,"
        " CASE WHEN stock_batches.expiry_on < ? THEN 'expired' ELSE 'expiring' END AS status"
        " FROM stock_batches"
        " JOIN stock_items ON stock_items.id = stock_batches.item_id"
        " LEFT JOIN stock_movements ON stock_movements.batch_id = stock_batches.id"
        " WHERE stock_batches.expiry_on <= ?"
        " GROUP BY stock_batches.id HAVING balance_milli > 0"
        " ORDER BY stock_batches.expiry_on, stock_batches.id",
        (as_of.isoformat(), as_of.isoformat(), horizon),
    ).fetchall()
    return [row_record(ExpiryEntry, row) for row in rows]


@dataclass(frozen=True)
class ItemValue:
    item_slug: str
    usable_value_cents: int
    expired_value_cents: int

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class Valuation:
    as_of: str
    items: tuple[ItemValue, ...]
    usable_value_cents: int
    expired_value_cents: int
    total_value_cents: int

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def stock_valuation(store: Store, *, as_of: date) -> Valuation:
    """Exact-cent value: balance milli-units times unit cost, half-up.

    Each batch is valued as ``(balance_milli * unit_cost_cents + 500)
    // 1000`` cents — half-up to the nearest cent per batch — then
    summed per item, split usable vs expired on ``as_of``.
    """
    rows = store.connection.execute(
        "SELECT item_slug,"
        " COALESCE(SUM(CASE WHEN expiry_on >= ? THEN value_cents ELSE 0 END), 0)"
        " AS usable_value_cents,"
        " COALESCE(SUM(CASE WHEN expiry_on < ? THEN value_cents ELSE 0 END), 0)"
        " AS expired_value_cents FROM ("
        " SELECT stock_items.slug AS item_slug, stock_batches.expiry_on AS expiry_on,"
        " (COALESCE(SUM(stock_movements.delta_milli), 0)"
        " * stock_batches.unit_cost_cents + 500) / 1000 AS value_cents"
        " FROM stock_batches"
        " JOIN stock_items ON stock_items.id = stock_batches.item_id"
        " LEFT JOIN stock_movements ON stock_movements.batch_id = stock_batches.id"
        " GROUP BY stock_batches.id"
        " HAVING COALESCE(SUM(stock_movements.delta_milli), 0) > 0)"
        " GROUP BY item_slug ORDER BY item_slug",
        (as_of.isoformat(), as_of.isoformat()),
    ).fetchall()
    items = tuple(row_record(ItemValue, row) for row in rows)
    usable = sum(item.usable_value_cents for item in items)
    expired = sum(item.expired_value_cents for item in items)
    return Valuation(as_of.isoformat(), items, usable, expired, usable + expired)


def low_stock(store: Store, *, as_of: date) -> list[ItemBalance]:
    """Items whose usable balance is at or below a set reorder threshold.

    A threshold of zero means no reorder point was set, so those items
    are never reported low merely for being empty.
    """
    rows = store.connection.execute(
        f"{_BALANCE_SELECT} GROUP BY stock_items.id"
        " HAVING reorder_threshold_milli > 0 AND usable_milli <= reorder_threshold_milli"
        " ORDER BY stock_items.slug",
        (as_of.isoformat(), as_of.isoformat()),
    ).fetchall()
    return [row_record(ItemBalance, row) for row in rows]
