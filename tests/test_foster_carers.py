"""Foster carers: creation rules and derived home-check state."""

from __future__ import annotations

from datetime import date

import pytest

from rookery.errors import ConflictError, InvalidInputError, NotFoundError
from rookery.foster_carers import create_carer, get_carer, list_carers
from rookery.store import Store


def test_create_carer_defaults_to_pending_check(store: Store) -> None:
    carer = create_carer(store, actor="ada", name="Mina Hart", capacity=3, email="mina@example.org")
    assert carer.slug == "mina-hart"
    assert carer.status == "active"
    assert carer.home_check_state(date(2026, 12, 28)) == "pending"
    assert get_carer(store, "mina-hart") == carer
    assert [row.slug for row in list_carers(store, status="active")] == ["mina-hart"]
    assert list_carers(store, status="left") == []


def test_create_carer_refuses_bad_capacity_and_duplicates(store: Store) -> None:
    with pytest.raises(InvalidInputError, match="capacity"):
        create_carer(store, actor="ada", name="Mina Hart", capacity=0)
    with pytest.raises(InvalidInputError, match="capacity"):
        create_carer(store, actor="ada", name="Mina Hart", capacity=21)
    create_carer(store, actor="ada", name="Mina Hart", capacity=2)
    with pytest.raises(ConflictError, match="already exists"):
        create_carer(store, actor="ada", name="Mina Hart", capacity=2)
    with pytest.raises(NotFoundError, match="no such foster carer"):
        get_carer(store, "ghost")
    with pytest.raises(InvalidInputError, match="status"):
        list_carers(store, status="retired")
