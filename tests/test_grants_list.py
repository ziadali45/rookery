import pytest

from helpers_funding import make_grant
from rookery.errors import InvalidInputError
from rookery.grants import list_grants
from rookery.store import Store


def test_list_grants_filters(store: Store) -> None:
    assert list_grants(store) == []
    make_grant(store)
    make_grant(store, funder="Hill Fund", title="Food Store")
    assert [g.funder for g in list_grants(store)] == ["Hill Fund", "River Trust"]
    assert len(list_grants(store, status="applied")) == 2
    assert list_grants(store, status="awarded") == []
    assert [g.title for g in list_grants(store, funder="River Trust")] == ["Aviary Roof"]
    with pytest.raises(InvalidInputError, match="status"):
        list_grants(store, status="pending")
