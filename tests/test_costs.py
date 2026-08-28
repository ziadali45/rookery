import pytest

from rookery.costs import list_costs
from rookery.errors import InvalidInputError, NotFoundError
from rookery.store import Store


def test_list_costs_before_any_exist(store: Store) -> None:
    assert list_costs(store) == []
    with pytest.raises(InvalidInputError, match="category"):
        list_costs(store, category="fun")
    with pytest.raises(NotFoundError, match="no such patient"):
        list_costs(store, patient_code="ghost-001")
