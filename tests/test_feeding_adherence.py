"""Adherence: eaten versus ration per day, exact basis points."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from helpers import make_patient, make_person, seed_kite_and_aviary
from rookery.diet_items import add_diet_item
from rookery.diet_plans import create_diet_plan
from rookery.errors import InvalidInputError
from rookery.feeding import record_feeding
from rookery.feeding_adherence import feeding_adherence
from rookery.store import Store

NOW = datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc)


@pytest.fixture()
def adherence_store(store: Store) -> Store:
    seed_kite_and_aviary(store)
    make_patient(store, weight_g=2000, admitted_at=datetime(2026, 12, 20, tzinfo=timezone.utc))
    make_person(store, name="Kim Keeper", email="kim@example.org", role="keeper")
    create_diet_plan(store, actor="ada", species_slug="red-kite", name="Kite recovery")
    add_diet_item(
        store, actor="ada", plan_slug="kite-recovery", food_name="Mouse", grams_per_kg_milli=50000
    )
    for fed_on, eaten in ((date(2026, 12, 22), 80000), (date(2026, 12, 23), 100000)):
        record_feeding(
            store,
            actor="ada",
            patient_code="kite-001",
            fed_on=fed_on,
            food_name="Mouse",
            offered_milli_g=100000,
            eaten_milli_g=eaten,
            fed_by_slug="kim-keeper",
            plan_slug="kite-recovery",
            now=NOW,
        )
    return store


def test_adherence_by_day(adherence_store: Store) -> None:
    report = feeding_adherence(
        adherence_store,
        "kite-001",
        "kite-recovery",
        start=date(2026, 12, 22),
        end=date(2026, 12, 23),
    )
    assert [day.adherence_bp for day in report.days] == [8000, 10000]
    assert report.overall_bp == 9000
    assert report.to_dict()["overall_bp"] == 9000


def test_adherence_empty_and_reversed(adherence_store: Store) -> None:
    empty = feeding_adherence(
        adherence_store, "kite-001", "kite-recovery", start=date(2026, 12, 1), end=date(2026, 12, 2)
    )
    assert empty.days == ()
    assert empty.overall_bp is None
    with pytest.raises(InvalidInputError):
        feeding_adherence(
            adherence_store,
            "kite-001",
            "kite-recovery",
            start=date(2026, 12, 23),
            end=date(2026, 12, 22),
        )
