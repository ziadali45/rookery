"""Overdue rotations: lifespan expiry and engagement summary."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from helpers import make_person, seed_kite_and_aviary
from rookery.enrichment_items import create_enrichment_item
from rookery.enrichment_overdue import overdue_rotations
from rookery.enrichment_rotations import start_rotation
from rookery.enrichment_sessions import log_session
from rookery.store import Store

NOW = datetime(2026, 12, 22, tzinfo=timezone.utc)


@pytest.fixture()
def overdue_store(store: Store) -> Store:
    seed_kite_and_aviary(store)
    make_person(store, name="Kim Keeper", email="kim@example.org", role="keeper")
    create_enrichment_item(
        store, actor="ada", name="Puzzle feeder", kind="foraging", habitat="aviary", lifespan_days=7
    )
    start_rotation(
        store,
        actor="ada",
        enclosure_slug="north-aviary",
        item_slug="puzzle-feeder",
        starts_on=date(2026, 12, 22),
        now=NOW,
    )
    log_session(
        store,
        actor="ada",
        rotation_id=1,
        observed_on=date(2026, 12, 22),
        engagement=5,
        observer_slug="kim-keeper",
        now=NOW,
    )
    return store


def test_overdue_after_lifespan(overdue_store: Store) -> None:
    assert overdue_rotations(overdue_store, as_of=date(2026, 12, 29)) == []
    rows = overdue_rotations(overdue_store, as_of=date(2027, 1, 1))
    assert len(rows) == 1
    assert rows[0].expires_on == "2026-12-29"
    assert rows[0].days_overdue == 3
    assert rows[0].sessions == 1
    assert rows[0].mean_engagement_milli == 5000
