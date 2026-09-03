"""Feeding records: offered/eaten rules and feeder eligibility."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from helpers import make_patient, make_person, seed_kite_and_aviary
from rookery.errors import InvalidInputError, PermissionRuleError
from rookery.feeding import list_feeding, record_feeding
from rookery.store import Store

NOW = datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc)


@pytest.fixture()
def feeding_store(store: Store) -> Store:
    seed_kite_and_aviary(store)
    make_patient(store, admitted_at=datetime(2026, 12, 20, 9, 0, tzinfo=timezone.utc))
    make_person(store, name="Kim Keeper", email="kim@example.org", role="keeper")
    return store


def _feed(store: Store, **overrides: object) -> object:
    values: dict[str, object] = {
        "actor": "ada",
        "patient_code": "kite-001",
        "fed_on": date(2026, 12, 22),
        "food_name": "Mouse",
        "offered_milli_g": 100000,
        "eaten_milli_g": 80000,
        "fed_by_slug": "kim-keeper",
        "now": NOW,
    }
    values.update(overrides)
    return record_feeding(store, **values)  # type: ignore[arg-type]


def test_record_and_list_feeding(feeding_store: Store) -> None:
    record = _feed(feeding_store)
    assert record.eaten_milli_g == 80000  # type: ignore[attr-defined]
    assert record.plan_slug is None  # type: ignore[attr-defined]
    assert [row.food_name for row in list_feeding(feeding_store, "kite-001")] == ["Mouse"]


def test_feeding_refusals(feeding_store: Store) -> None:
    with pytest.raises(InvalidInputError):
        _feed(feeding_store, eaten_milli_g=100001)
    with pytest.raises(InvalidInputError):
        _feed(feeding_store, fed_on=date(2026, 12, 23))
    with pytest.raises(InvalidInputError):
        _feed(feeding_store, fed_on=date(2026, 12, 19))
    make_person(
        feeding_store, name="Cora Coordinator", email="cora@example.org", role="coordinator"
    )
    with pytest.raises(PermissionRuleError):
        _feed(feeding_store, fed_by_slug="cora-coordinator")
