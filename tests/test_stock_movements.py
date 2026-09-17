from datetime import date

import pytest

from helpers import make_patient, make_species, make_stock_item, receive_stock
from rookery.errors import ConflictError, InvalidInputError, NotFoundError
from rookery.stock_batches import get_batch
from rookery.stock_movements import adjust_stock, issue_stock, list_movements, waste_stock
from rookery.store import Store

ON = date(2026, 12, 10)


def _seed_two_lots(store: Store) -> tuple[int, int]:
    make_stock_item(store)
    later = receive_stock(
        store, lot_code="lot-late", quantity_milli=5_000, expiry_on=date(2027, 9, 1)
    )
    sooner = receive_stock(
        store, lot_code="lot-soon", quantity_milli=4_000, expiry_on=date(2027, 1, 15)
    )
    return sooner.id, later.id


def test_issue_allocates_fefo(store: Store) -> None:
    sooner_id, later_id = _seed_two_lots(store)
    result = issue_stock(
        store, actor="ada", item_slug="meloxicam", quantity_milli=6_000, occurred_on=ON
    )
    assert [(a.batch_id, a.quantity_milli) for a in result.allocations] == [
        (sooner_id, 4_000),
        (later_id, 2_000),
    ]
    assert get_batch(store, sooner_id).balance_milli == 0
    assert get_batch(store, later_id).balance_milli == 3_000
    assert result.to_dict()["quantity_milli"] == 6_000


def test_issue_refuses_insufficient_without_partial(store: Store) -> None:
    sooner_id, _later_id = _seed_two_lots(store)
    with pytest.raises(ConflictError):
        issue_stock(store, actor="ada", item_slug="meloxicam", quantity_milli=9_001, occurred_on=ON)
    assert get_batch(store, sooner_id).balance_milli == 4_000
    count = store.connection.execute(
        "SELECT COUNT(*) AS n FROM stock_movements WHERE kind = 'issue'"
    ).fetchone()["n"]
    assert count == 0


def test_issue_skips_expired_batches(store: Store) -> None:
    make_stock_item(store)
    receive_stock(store, lot_code="lot-old", quantity_milli=5_000, expiry_on=date(2026, 12, 5))
    fresh = receive_stock(store, lot_code="lot-fresh", quantity_milli=5_000)
    result = issue_stock(
        store, actor="ada", item_slug="meloxicam", quantity_milli=1_000, occurred_on=ON
    )
    assert [a.batch_id for a in result.allocations] == [fresh.id]
    with pytest.raises(ConflictError):
        issue_stock(store, actor="ada", item_slug="meloxicam", quantity_milli=4_001, occurred_on=ON)


def test_issue_to_patient_records_patient(store: Store) -> None:
    make_species(store)
    make_patient(store)
    _seed_two_lots(store)
    result = issue_stock(
        store,
        actor="ada",
        item_slug="meloxicam",
        quantity_milli=500,
        occurred_on=ON,
        patient_code="kite-001",
        reason="daily dose",
    )
    assert result.patient_code == "kite-001"
    row = store.connection.execute(
        "SELECT patients.code AS code FROM stock_movements"
        " JOIN patients ON patients.id = stock_movements.patient_id"
        " WHERE stock_movements.kind = 'issue'"
    ).fetchone()
    assert row["code"] == "kite-001"
    with pytest.raises(NotFoundError):
        issue_stock(
            store,
            actor="ada",
            item_slug="meloxicam",
            quantity_milli=1,
            occurred_on=ON,
            patient_code="ghost",
        )


def test_waste_and_adjust_keep_balance_non_negative(store: Store) -> None:
    make_stock_item(store)
    batch = receive_stock(store, quantity_milli=5_000)
    wasted = waste_stock(
        store,
        actor="ada",
        batch_id=batch.id,
        quantity_milli=1_500,
        reason="expired",
        occurred_on=ON,
    )
    assert wasted.delta_milli == -1_500
    assert get_batch(store, batch.id).balance_milli == 3_500
    adjusted = adjust_stock(
        store,
        actor="ada",
        batch_id=batch.id,
        delta_milli=-500,
        reason="count correction",
        occurred_on=ON,
    )
    assert adjusted.kind == "adjust"
    assert get_batch(store, batch.id).balance_milli == 3_000
    with pytest.raises(ConflictError):
        waste_stock(
            store,
            actor="ada",
            batch_id=batch.id,
            quantity_milli=3_001,
            reason="expired",
            occurred_on=ON,
        )
    assert get_batch(store, batch.id).balance_milli == 3_000


def test_waste_and_adjust_require_reason_and_nonzero(store: Store) -> None:
    make_stock_item(store)
    batch = receive_stock(store)
    with pytest.raises(InvalidInputError):
        waste_stock(
            store,
            actor="ada",
            batch_id=batch.id,
            quantity_milli=1,
            reason=" ",
            occurred_on=ON,
        )
    with pytest.raises(InvalidInputError):
        adjust_stock(
            store,
            actor="ada",
            batch_id=batch.id,
            delta_milli=0,
            reason="count",
            occurred_on=ON,
        )
    with pytest.raises(NotFoundError):
        waste_stock(
            store,
            actor="ada",
            batch_id=999,
            quantity_milli=1,
            reason="expired",
            occurred_on=ON,
        )


def test_list_movements_filters(store: Store) -> None:
    make_stock_item(store)
    batch = receive_stock(store)
    waste_stock(
        store,
        actor="ada",
        batch_id=batch.id,
        quantity_milli=100,
        reason="spoiled",
        occurred_on=ON,
    )
    assert [m.kind for m in list_movements(store)] == ["receive", "waste"]
    assert [m.kind for m in list_movements(store, kind="waste")] == ["waste"]
    assert list_movements(store, item_slug="ghost") == []
    assert len(list_movements(store, batch_id=batch.id, limit=1)) == 1
    with pytest.raises(InvalidInputError):
        list_movements(store, kind="steal")
