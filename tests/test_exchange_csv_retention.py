"""Retention CSV exports."""

from helpers_retention import make_policy
from rookery.exchange_csv import export_csv
from rookery.store import Store


def test_retention_csv(store: Store) -> None:
    make_policy(store)
    policies = export_csv(store, kind="retention-policies").splitlines()
    assert "clinical-records-archive" in policies[1]
    disposals = export_csv(store, kind="disposals").splitlines()
    assert disposals[0].startswith("policy,method")
