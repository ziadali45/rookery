"""Seed builders for file-drop tests."""

from __future__ import annotations

from rookery.drop_channels import DropChannel, create_channel
from rookery.store import Store


def make_channel(store: Store, **overrides: object) -> DropChannel:
    values: dict[str, object] = {
        "actor": "ada",
        "name": "Lab results inbox",
        "kind": "lab-results",
        "expected_format": "csv",
        "max_bytes": 1048576,
    }
    values.update(overrides)
    return create_channel(store, **values)  # type: ignore[arg-type]
