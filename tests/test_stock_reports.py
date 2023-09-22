from datetime import date

from helpers import make_stock_item, receive_stock
from rookery.stock_movements import issue_stock
from rookery.stock_reports import item_balances, low_stock
from rookery.store import Store

AS_OF = date(2026, 12, 10)


def test_item_balances_split_usable_and_expired(store: Store) -> None:
    make_stock_item(store, reorder_threshold_milli=2_000)
    make_stock_item(store, name="Seed mix", kind="food", unit="gram")
    receive_stock(
        store,
        lot_code="lot-old",
        quantity_milli=3_000,
        received_on=date(2026, 11, 1),
        expiry_on=date(2026, 12, 1),
    )
    receive_stock(store, lot_code="lot-fresh", quantity_milli=5_000)
    issue_stock(store, actor="ada", item_slug="meloxicam", quantity_milli=1_000, occurred_on=AS_OF)
    balances = {row.item_slug: row for row in item_balances(store, as_of=AS_OF)}
    assert balances["meloxicam"].balance_milli == 7_000
    assert balances["meloxicam"].usable_milli == 4_000
    assert balances["meloxicam"].expired_milli == 3_000
    assert balances["seed-mix"].balance_milli == 0


def test_low_stock_uses_usable_at_or_below_threshold(store: Store) -> None:
    make_stock_item(store, reorder_threshold_milli=4_000)
    make_stock_item(store, name="Seed mix", kind="food", unit="gram")
    receive_stock(
        store,
        lot_code="lot-old",
        quantity_milli=9_000,
        received_on=date(2026, 11, 1),
        expiry_on=date(2026, 12, 1),
    )
    receive_stock(store, lot_code="lot-fresh", quantity_milli=4_000)
    rows = low_stock(store, as_of=AS_OF)
    assert [row.item_slug for row in rows] == ["meloxicam"]
    assert rows[0].usable_milli == 4_000
