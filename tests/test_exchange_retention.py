"""Retention exchange group."""

from helpers_retention import make_policy
from rookery.exchange import export_bundle, group_tables
from rookery.store import Store


def test_retention_group_exports_policies(store: Store) -> None:
    make_policy(store)
    assert group_tables("retention")[0] == "retention_policies"
    bundle = export_bundle(store, group="retention")
    tables = bundle["tables"]
    assert isinstance(tables, dict) and len(tables["retention_policies"]) == 1
