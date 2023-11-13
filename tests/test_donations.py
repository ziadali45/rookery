import pytest

from rookery.donations import get_donation, list_donations
from rookery.errors import NotFoundError
from rookery.store import Store


def test_donation_reads_before_any_exist(store: Store) -> None:
    assert list_donations(store) == []
    assert list_donations(store, fund="aviary") == []
    with pytest.raises(NotFoundError, match="no such donation"):
        get_donation(store, "rcpt-001")
