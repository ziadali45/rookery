"""Sample status changes write matching custody events."""

from __future__ import annotations

from datetime import date

import pytest

from helpers_research import make_sample
from rookery.errors import StateTransitionError
from rookery.sample_custody import custody_history
from rookery.sample_status import change_sample_status
from rookery.store import Store


def test_store_then_ship(store: Store) -> None:
    sample = make_sample(store)
    stored = change_sample_status(
        store,
        actor="ada",
        sample_id=sample.id,
        new_status="stored",
        holder="Freezer A",
        on=date(2026, 3, 2),
    )
    assert stored.status == "stored"
    shipped = change_sample_status(
        store,
        actor="ada",
        sample_id=sample.id,
        new_status="shipped",
        holder="University Lab",
        on=date(2026, 3, 5),
    )
    assert shipped.status == "shipped"
    assert [e.event for e in custody_history(store, sample.id)] == [
        "collected",
        "received",
        "shipped",
    ]
    with pytest.raises(StateTransitionError):
        change_sample_status(
            store,
            actor="ada",
            sample_id=sample.id,
            new_status="collected",
            holder="x",
            on=date(2026, 3, 6),
        )
