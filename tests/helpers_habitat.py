"""Habitat and partnership test seeds."""

from __future__ import annotations

from rookery.grounds_zones import GroundsZone, create_zone
from rookery.store import Store


def make_zone(store: Store, **overrides: object) -> GroundsZone:
    values: dict[str, object] = {
        "actor": "ada",
        "name": "North Pond",
        "kind": "pond",
        "area_sqm": 2400,
    }
    values.update(overrides)
    return create_zone(store, **values)  # type: ignore[arg-type]
