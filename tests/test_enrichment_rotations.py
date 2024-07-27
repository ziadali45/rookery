"""Rotations: habitat match, single active placement, removal."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from helpers import seed_kite_and_aviary
from rookery.enrichment_items import create_enrichment_item
from rookery.enrichment_rotations import end_rotation, list_rotations, start_rotation
from rookery.errors import ConflictError, InvalidInputError, StateTransitionError
from rookery.store import Store

NOW = datetime(2026, 12, 22, tzinfo=timezone.utc)


@pytest.fixture()
def rotation_store(store: Store) -> Store:
    seed_kite_and_aviary(store)
    create_enrichment_item(
        store,
        actor="ada",
        name="Puzzle feeder",
        kind="foraging",
        habitat="aviary",
        lifespan_days=14,
    )
    create_enrichment_item(
        store, actor="ada", name="Mirror", kind="sensory", habitat="indoor", lifespan_days=30
    )
    return store


def _start(store: Store, item: str = "puzzle-feeder") -> object:
    return start_rotation(
        store,
        actor="ada",
        enclosure_slug="north-aviary",
        item_slug=item,
        starts_on=date(2026, 12, 22),
        now=NOW,
    )


def test_rotation_lifecycle(rotation_store: Store) -> None:
    rotation = _start(rotation_store)
    assert rotation.expires_on == "2027-01-05"  # type: ignore[attr-defined]
    with pytest.raises(ConflictError):
        _start(rotation_store)
    ended = end_rotation(
        rotation_store,
        actor="ada",
        rotation_id=rotation.id,
        removed_on=date(2026, 12, 22),
        now=NOW,  # type: ignore[attr-defined]
    )
    assert ended.removed_on == "2026-12-22"
    assert list_rotations(rotation_store, active_only=True) == []
    with pytest.raises(StateTransitionError):
        end_rotation(
            rotation_store,
            actor="ada",
            rotation_id=rotation.id,
            removed_on=date(2026, 12, 22),
            now=NOW,  # type: ignore[attr-defined]
        )


def test_rotation_habitat_mismatch(rotation_store: Store) -> None:
    with pytest.raises(InvalidInputError):
        _start(rotation_store, item="mirror")
