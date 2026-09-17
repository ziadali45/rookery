"""Retention grouped counts."""

from helpers_retention import make_policy
from rookery.retention_counts import policies_by_class
from rookery.store import Store


def test_policies_by_class(store: Store) -> None:
    make_policy(store)
    rows = policies_by_class(store)
    assert [(row.record_class, row.active) for row in rows] == [("clinical", 1)]
