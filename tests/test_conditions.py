"""Conditions catalogue: protocol fields validated, never clamped."""

import pytest

from helpers_disease import make_condition
from rookery.conditions import get_condition, list_conditions
from rookery.errors import ConflictError, InvalidInputError, NotFoundError
from rookery.store import Store


def test_create_and_read_condition(store: Store) -> None:
    condition = make_condition(store)
    assert condition.slug == "avian-influenza"
    assert condition.notifiable is True
    assert get_condition(store, "avian-influenza").isolation_days == 14
    assert [c.slug for c in list_conditions(store)] == ["avian-influenza"]


def test_duplicate_condition_refused(store: Store) -> None:
    make_condition(store)
    with pytest.raises(ConflictError):
        make_condition(store)


def test_list_filtered_by_category(store: Store) -> None:
    make_condition(store)
    make_condition(store, name="Aspergillosis", category="fungal")
    assert [c.slug for c in list_conditions(store, category="fungal")] == ["aspergillosis"]
    with pytest.raises(InvalidInputError):
        list_conditions(store, category="prion")


def test_unknown_condition_refused(store: Store) -> None:
    with pytest.raises(NotFoundError):
        get_condition(store, "nope")


@pytest.mark.parametrize(
    "overrides",
    [
        {"category": "prion"},
        {"ppe_level": "hazmat"},
        {"isolation_days": -1},
        {"isolation_days": 366},
        {"clearance_negatives": 11},
        {"outbreak_threshold": 1},
    ],
)
def test_protocol_values_validated(store: Store, overrides: dict[str, object]) -> None:
    with pytest.raises(InvalidInputError):
        make_condition(store, **overrides)  # type: ignore[arg-type]
