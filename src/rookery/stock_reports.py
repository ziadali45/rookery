"""Stock reports: balances, expiry, low stock, and valuation.

Balances are derived from the append-only movements with grouped SQL —
never stored, never summed row by row in Python. "Usable" always means
unexpired on the stated reference date; the expiry day itself counts as
usable, matching issue allocation. Valuation rounds half-up to the
nearest cent per batch, then sums exact cents.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date

from rookery.records import row_record
from rookery.store import Store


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
