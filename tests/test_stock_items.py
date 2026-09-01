import pytest

from rookery.errors import ConflictError, InvalidInputError, NotFoundError
from rookery.stock_items import create_stock_item, get_stock_item, list_stock_items
from rookery.store import Store


def _mice(store: Store) -> None:
    create_stock_item(
        store,
        actor="ada",
        name="Frozen mice",
        kind="food",
        unit="item",
        reorder_threshold_milli=20_000,
    )


def test_create_and_get_item(store: Store) -> None:
    _mice(store)
    item = get_stock_item(store, "frozen-mice")
    assert (item.kind, item.unit, item.reorder_threshold_milli) == ("food", "item", 20_000)
    assert item.to_dict()["slug"] == "frozen-mice"


def test_duplicate_item_conflicts(store: Store) -> None:
    _mice(store)
    with pytest.raises(ConflictError):
        _mice(store)


@pytest.mark.parametrize(
    "overrides",
    [
        {"kind": "toy"},
        {"unit": "kilogram"},
        {"reorder_threshold_milli": -1},
        {"name": "  "},
        {"actor": ""},
    ],
)
def test_create_item_refuses_bad_input(store: Store, overrides: dict[str, object]) -> None:
    fields: dict[str, object] = {
        "actor": "ada",
        "name": "Meloxicam",
        "kind": "medicine",
        "unit": "millilitre",
    }
    fields.update(overrides)
    with pytest.raises(InvalidInputError):
        create_stock_item(store, **fields)  # type: ignore[arg-type]
    assert list_stock_items(store) == []


def test_missing_item_and_list_filter(store: Store) -> None:
    with pytest.raises(NotFoundError):
        get_stock_item(store, "ghost")
    _mice(store)
    create_stock_item(store, actor="ada", name="Meloxicam", kind="medicine", unit="millilitre")
    assert [item.slug for item in list_stock_items(store)] == ["frozen-mice", "meloxicam"]
    assert [item.slug for item in list_stock_items(store, kind="medicine")] == ["meloxicam"]
    with pytest.raises(InvalidInputError):
        list_stock_items(store, kind="toy")
