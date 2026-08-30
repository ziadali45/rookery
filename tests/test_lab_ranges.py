import pytest

from helpers import make_species
from rookery.errors import InvalidInputError, NotFoundError
from rookery.lab_ranges import list_reference_ranges, set_reference_range
from rookery.lab_types import create_lab_test_type
from rookery.store import Store


@pytest.fixture()
def store() -> Store:
    opened = Store.in_memory()
    make_species(opened)
    create_lab_test_type(opened, actor="ada", name="Glucose", unit="mmol/L")
    return opened


def set_range(store: Store, **overrides: object) -> object:
    kwargs: dict[str, object] = {
        "actor": "ada",
        "test_type_slug": "glucose",
        "species_slug": "red-kite",
        "low_milli": 8000,
        "high_milli": 16000,
    }
    kwargs.update(overrides)
    return set_reference_range(store, **kwargs)  # type: ignore[arg-type]


def test_set_replace_and_list_range(store: Store) -> None:
    created = set_range(store)
    assert created.low_milli == 8000  # type: ignore[attr-defined]
    replaced = set_range(store, low_milli=9000)
    assert replaced.id == created.id  # type: ignore[attr-defined]
    assert [item.low_milli for item in list_reference_ranges(store)] == [9000]
    assert list_reference_ranges(store, test_type_slug="urea") == []


def test_range_refusals(store: Store) -> None:
    with pytest.raises(InvalidInputError):
        set_range(store, low_milli=17000)
    with pytest.raises(NotFoundError):
        set_range(store, species_slug="ghost")
    with pytest.raises(NotFoundError):
        set_range(store, test_type_slug="urea")
