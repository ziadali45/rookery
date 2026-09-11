"""Retention summary."""

from helpers_retention import make_policy
from rookery.retention_summary import retention_summary
from rookery.store import Store


def test_summary_counts(store: Store) -> None:
    make_policy(store)
    summary = retention_summary(store)
    assert summary.policies == 1 and summary.active_holds == 0 and summary.disposals == 0
