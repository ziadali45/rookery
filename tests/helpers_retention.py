"""Seed builders for retention tests."""

from __future__ import annotations

from rookery.retention_policies import RetentionPolicy, create_policy
from rookery.store import Store


def make_policy(store: Store, **overrides: object) -> RetentionPolicy:
    values: dict[str, object] = {
        "actor": "ada",
        "name": "Clinical records archive",
        "record_class": "clinical",
        "retain_days": 2555,
        "action": "archive",
    }
    values.update(overrides)
    return create_policy(store, **values)  # type: ignore[arg-type]
