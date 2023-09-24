from datetime import date

import pytest

from helpers import make_stock_item, receive_stock
from rookery.errors import InvalidInputError
from rookery.stock_movements import issue_stock, waste_stock
from rookery.stock_reports import expiry_report, item_balances, low_stock, stock_valuation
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


def test_expiry_report_expired_and_expiring(store: Store) -> None:
    make_stock_item(store)
    receive_stock(
        store,
        lot_code="lot-old",
        quantity_milli=1_000,
        received_on=date(2026, 11, 1),
        expiry_on=date(2026, 12, 1),
    )
    receive_stock(store, lot_code="lot-soon", quantity_milli=2_000, expiry_on=date(2026, 12, 25))
    receive_stock(store, lot_code="lot-far", quantity_milli=3_000, expiry_on=date(2027, 12, 1))
    empty = receive_stock(
        store, lot_code="lot-empty", quantity_milli=500, expiry_on=date(2026, 12, 20)
    )
    waste_stock(
        store,
        actor="ada",
        batch_id=empty.id,
        quantity_milli=500,
        reason="spoiled",
        occurred_on=AS_OF,
    )
    rows = expiry_report(store, as_of=AS_OF, within_days=30)
    assert [(row.lot_code, row.status, row.days_until_expiry) for row in rows] == [
        ("lot-old", "expired", -9),
        ("lot-soon", "expiring", 15),
    ]
    with pytest.raises(InvalidInputError):
        expiry_report(store, as_of=AS_OF, within_days=-1)


def test_valuation_half_up_per_batch_split_expired(store: Store) -> None:
    make_stock_item(store)
    # 1500 milli-units at 333 cents/unit = 499.5 cents -> 500 half-up.
    receive_stock(store, lot_code="lot-fresh", quantity_milli=1_500, unit_cost_cents=333)
    receive_stock(
        store,
        lot_code="lot-old",
        quantity_milli=2_000,
        unit_cost_cents=100,
        received_on=date(2026, 11, 1),
        expiry_on=date(2026, 12, 1),
    )
    value = stock_valuation(store, as_of=AS_OF)
    assert value.usable_value_cents == 500
    assert value.expired_value_cents == 200
    assert value.total_value_cents == 700
    assert value.items[0].item_slug == "meloxicam"
    assert value.to_dict()["as_of"] == "2026-12-10"
