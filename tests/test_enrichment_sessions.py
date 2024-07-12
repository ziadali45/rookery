"""Sessions: engagement bounds and rotation window rules."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from helpers import make_person, seed_kite_and_aviary
from rookery.enrichment_items import create_enrichment_item
from rookery.enrichment_rotations import start_rotation
from rookery.enrichment_sessions import list_sessions, log_session
from rookery.errors import InvalidInputError
from rookery.store import Store

NOW = datetime(2026, 12, 23, tzinfo=timezone.utc)


@pytest.fixture()
def session_store(store: Store) -> Store:
    seed_kite_and_aviary(store)
    make_person(store, name="Kim Keeper", email="kim@example.org", role="keeper")
    create_enrichment_item(
        store,
        actor="ada",
        name="Puzzle feeder",
        kind="foraging",
        habitat="aviary",
        lifespan_days=14,
    )
    start_rotation(
        store,
        actor="ada",
        enclosure_slug="north-aviary",
        item_slug="puzzle-feeder",
        starts_on=date(2026, 12, 22),
        now=NOW,
    )
    return store


def _log(store: Store, **overrides: object) -> object:
    values: dict[str, object] = {
        "actor": "ada",
        "rotation_id": 1,
        "observed_on": date(2026, 12, 23),
        "engagement": 4,
        "observer_slug": "kim-keeper",
        "now": NOW,
    }
    values.update(overrides)
    return log_session(store, **values)  # type: ignore[arg-type]


def test_log_and_list_session(session_store: Store) -> None:
    session = _log(session_store)
    assert session.engagement == 4  # type: ignore[attr-defined]
    assert [row.id for row in list_sessions(session_store, 1)] == [session.id]  # type: ignore[attr-defined]


def test_session_refusals(session_store: Store) -> None:
    with pytest.raises(InvalidInputError):
        _log(session_store, engagement=6)
    with pytest.raises(InvalidInputError):
        _log(session_store, observed_on=date(2026, 12, 21))
    with pytest.raises(InvalidInputError):
        _log(session_store, observed_on=date(2026, 12, 24))
