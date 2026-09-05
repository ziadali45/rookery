import pytest

from helpers import seed_ready_patient
from rookery.errors import InvalidInputError, NotFoundError
from rookery.sightings import list_sightings
from rookery.store import Store


def test_list_sightings_before_any_exist(store: Store) -> None:
    seed_ready_patient(store)
    assert list_sightings(store, "kite-001") == []
    with pytest.raises(NotFoundError, match="no such patient"):
        list_sightings(store, "ghost-001")
    with pytest.raises(InvalidInputError, match="condition"):
        list_sightings(store, "kite-001", condition="fine")
