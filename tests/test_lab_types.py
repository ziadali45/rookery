import pytest

from rookery.errors import ConflictError, InvalidInputError, NotFoundError
from rookery.lab_types import create_lab_test_type, get_lab_test_type, list_lab_test_types
from rookery.store import Store


def test_create_and_list_lab_test_types(store: Store) -> None:
    created = create_lab_test_type(store, actor="ada", name="Packed cell volume", unit="percent")
    assert created.slug == "packed-cell-volume"
    assert get_lab_test_type(store, "packed-cell-volume") == created
    create_lab_test_type(store, actor="ada", name="Glucose", unit="mmol/L")
    assert [item.slug for item in list_lab_test_types(store)] == [
        "glucose",
        "packed-cell-volume",
    ]


def test_lab_test_type_refusals(store: Store) -> None:
    create_lab_test_type(store, actor="ada", name="Glucose", unit="mmol/L")
    with pytest.raises(ConflictError):
        create_lab_test_type(store, actor="ada", name="Glucose", unit="mg/dL")
    with pytest.raises(InvalidInputError):
        create_lab_test_type(store, actor="ada", name="Urea", unit="  ")
    with pytest.raises(NotFoundError):
        get_lab_test_type(store, "urea")
