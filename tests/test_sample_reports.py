"""Sample inventory counts and ageing queue."""

from __future__ import annotations

from datetime import date

from helpers_research import make_sample
from rookery.sample_reports import ageing_samples, sample_inventory
from rookery.store import Store


def test_inventory_and_ageing(store: Store) -> None:
    sample = make_sample(store)
    rows = sample_inventory(store)
    assert [(r.storage_location, r.status, r.samples) for r in rows] == [
        ("Freezer A", "collected", 1)
    ]
    assert ageing_samples(store, as_of=date(2026, 4, 1)) == []
    aged = ageing_samples(store, as_of=date(2026, 7, 1))
    assert [s.id for s in aged] == [sample.id]
