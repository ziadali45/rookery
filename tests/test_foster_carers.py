"""Foster carers: creation rules and derived home-check state."""

from __future__ import annotations

from datetime import date

import pytest

from helpers import foster_store, make_checked_carer
from rookery.errors import ConflictError, InvalidInputError, NotFoundError, StateTransitionError
from rookery.foster_carers import (
    change_carer_status,
    create_carer,
    get_carer,
    list_carers,
    record_home_check,
)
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


def test_home_check_state_derives_from_dates(store: Store) -> None:
    create_carer(store, actor="ada", name="Mina Hart", capacity=2)
    carer = record_home_check(
        store,
        actor="ada",
        slug="mina-hart",
        outcome="passed",
        checked_on=date(2026, 12, 1),
        expires_on=date(2027, 6, 1),
    )
    assert carer.home_check_state(date(2027, 5, 31)) == "valid"
    assert carer.home_check_state(date(2027, 6, 1)) == "expired"
    failed = record_home_check(
        store,
        actor="ada",
        slug="mina-hart",
        outcome="failed",
        checked_on=date(2027, 6, 2),
        expires_on=date(2027, 9, 2),
    )
    assert failed.home_check_state(date(2027, 6, 3)) == "failed"
    with pytest.raises(InvalidInputError, match="expiry"):
        record_home_check(
            store,
            actor="ada",
            slug="mina-hart",
            outcome="passed",
            checked_on=date(2027, 6, 2),
            expires_on=date(2027, 6, 2),
        )


def test_carer_status_transitions(store: Store) -> None:
    create_carer(store, actor="ada", name="Mina Hart", capacity=2)
    paused = change_carer_status(store, actor="ada", slug="mina-hart", new_status="paused")
    assert paused.status == "paused"
    with pytest.raises(StateTransitionError, match="already paused"):
        change_carer_status(store, actor="ada", slug="mina-hart", new_status="paused")
    left = change_carer_status(store, actor="ada", slug="mina-hart", new_status="left")
    assert left.status == "left"
    back = change_carer_status(store, actor="ada", slug="mina-hart", new_status="active")
    assert back.status == "active"


def test_foster_helpers_seed_checked_carer_and_patient(store: Store) -> None:
    foster_store(store)
    carer = get_carer(store, "mina-hart")
    assert carer.home_check_state(date(2026, 12, 28)) == "valid"
    other = make_checked_carer(store, name="Jonas Reid", capacity=1)
    assert other.capacity == 1
