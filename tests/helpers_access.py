"""Seed builders for accessibility tests."""

from __future__ import annotations

from rookery.access_profiles import AccessProfile, create_profile
from rookery.store import Store


def make_profile(store: Store, **overrides: object) -> AccessProfile:
    values: dict[str, object] = {
        "actor": "ada",
        "name": "Sam Rivers",
        "preferred_format": "large-print",
        "contact_method": "post",
        "font_points": 18,
    }
    values.update(overrides)
    return create_profile(store, **values)  # type: ignore[arg-type]
