"""Retention grouped counts."""

from helpers_retention import make_policy
from rookery.retention_counts import (
    disposals_by_method,
    items_by_outcome,
    policies_by_class,
    runs_by_status,
)
from rookery.store import Store


def test_policies_by_class(store: Store) -> None:
    make_policy(store)
    rows = policies_by_class(store)
    assert [(row.record_class, row.active) for row in rows] == [("clinical", 1)]


def test_runs_by_status_empty(store: Store) -> None:
    assert runs_by_status(store) == []


def test_items_by_outcome_empty(store: Store) -> None:
    assert items_by_outcome(store) == []


def test_disposals_by_method_empty(store: Store) -> None:
    assert disposals_by_method(store) == []
