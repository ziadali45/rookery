from datetime import date

import pytest

from helpers import make_stock_item, receive_stock
from rookery.errors import ConflictError, InvalidInputError, NotFoundError
from rookery.stock_batches import get_batch, list_batches, receive_batch
from rookery.store import Store


def test_receive_batch_balance_matches_quantity(store: Store) -> None:
    make_stock_item(store)
    batch = receive_stock(store)
    assert batch.balance_milli == batch.quantity_milli == 10_000
    assert batch.item_slug == "meloxicam"
    assert batch.supplier == ""
    assert get_batch(store, batch.id) == batch
    movement = store.connection.execute(
        "SELECT kind, delta_milli, actor FROM stock_movements"
    ).fetchone()
    assert (movement["kind"], movement["delta_milli"], movement["actor"]) == (
        "receive",
        10_000,
        "ada",
    )


def test_duplicate_lot_conflicts_per_item(store: Store) -> None:
    make_stock_item(store)
    receive_stock(store)
    with pytest.raises(ConflictError):
        receive_stock(store)
    make_stock_item(store, name="Frozen mice", kind="food", unit="item")
    other = receive_stock(store, item_slug="frozen-mice")
    assert other.lot_code == "lot-a"


@pytest.mark.parametrize(
    "overrides",
    [
        {"quantity_milli": 0},
        {"unit_cost_cents": -1},
        {"expiry_on": date(2026, 12, 1)},
        {"lot_code": " "},
        {"item_slug": "ghost"},
    ],
)
def test_receive_refuses_bad_input(store: Store, overrides: dict[str, object]) -> None:
    make_stock_item(store)
    fields: dict[str, object] = {
        "actor": "ada",
        "item_slug": "meloxicam",
        "lot_code": "lot-a",
        "quantity_milli": 1000,
        "received_on": date(2026, 12, 1),
        "expiry_on": date(2027, 6, 1),
        "unit_cost_cents": 250,
    }
    fields.update(overrides)
    error = NotFoundError if overrides.get("item_slug") == "ghost" else InvalidInputError
    with pytest.raises(error):
        receive_batch(store, **fields)  # type: ignore[arg-type]
    assert list_batches(store) == []


def test_list_batches_fefo_order_and_expiry(store: Store) -> None:
    make_stock_item(store)
    later = receive_stock(store, lot_code="lot-late", expiry_on=date(2027, 9, 1))
    sooner = receive_stock(store, lot_code="lot-soon", expiry_on=date(2027, 1, 15))
    assert [batch.id for batch in list_batches(store)] == [sooner.id, later.id]
    assert [batch.id for batch in list_batches(store, item_slug="meloxicam")] == [
        sooner.id,
        later.id,
    ]
    assert list_batches(store, item_slug="ghost") == []
    assert sooner.is_expired_on(date(2027, 1, 15)) is False
    assert sooner.is_expired_on(date(2027, 1, 16)) is True
    with pytest.raises(NotFoundError):
        get_batch(store, 999)
