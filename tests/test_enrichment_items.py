"""Enrichment catalogue: kinds, habitats, lifespan bounds."""

from __future__ import annotations

import pytest

from rookery.enrichment_items import create_enrichment_item, list_enrichment_items
from rookery.errors import ConflictError, InvalidInputError
from rookery.store import Store


def _create(store: Store, **overrides: object) -> object:
    values: dict[str, object] = {
        "actor": "ada",
        "name": "Puzzle feeder",
        "kind": "foraging",
        "habitat": "aviary",
        "lifespan_days": 30,
    }
    values.update(overrides)
    return create_enrichment_item(store, **values)  # type: ignore[arg-type]


def test_create_and_filter_items(store: Store) -> None:
    item = _create(store)
    assert item.slug == "puzzle-feeder"  # type: ignore[attr-defined]
    _create(store, name="Mirror", kind="sensory", habitat="indoor")
    assert [row.slug for row in list_enrichment_items(store, habitat="aviary")] == ["puzzle-feeder"]
    assert [row.slug for row in list_enrichment_items(store, kind="sensory")] == ["mirror"]


def test_item_refusals(store: Store) -> None:
    _create(store)
    with pytest.raises(ConflictError):
        _create(store)
    with pytest.raises(InvalidInputError):
        _create(store, name="Ball", kind="shiny")
    with pytest.raises(InvalidInputError):
        _create(store, name="Ball", lifespan_days=0)
    with pytest.raises(InvalidInputError):
        list_enrichment_items(store, habitat="moon")
