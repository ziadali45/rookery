import pytest

from rookery.donors import create_donor, get_donor, list_donors
from rookery.errors import ConflictError, InvalidInputError, NotFoundError
from rookery.store import Store


def test_create_and_get_donor(store: Store) -> None:
    donor = create_donor(store, actor="ada", name="Moor Trust", email="Gifts@Example.org")
    assert donor.slug == "moor-trust"
    assert donor.email == "gifts@example.org"
    assert get_donor(store, "moor-trust") == donor
    with pytest.raises(ConflictError, match="already exists"):
        create_donor(store, actor="ada", name="Moor Trust")
    with pytest.raises(NotFoundError, match="no such donor"):
        get_donor(store, "nobody")
    with pytest.raises(InvalidInputError, match="email"):
        create_donor(store, actor="ada", name="Bad Email", email="not-an-email")


def test_list_donors_sorted_by_name(store: Store) -> None:
    assert list_donors(store) == []
    create_donor(store, actor="ada", name="Zebra Fund")
    create_donor(store, actor="ada", name="Alpha Trust")
    assert [donor.slug for donor in list_donors(store)] == ["alpha-trust", "zebra-fund"]
