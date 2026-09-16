"""Access exchange group."""

from helpers_access import make_profile
from rookery.exchange import export_bundle, group_tables
from rookery.store import Store


def test_access_group_exports_profiles(store: Store) -> None:
    make_profile(store)
    assert group_tables("access")[0] == "access_profiles"
    bundle = export_bundle(store, group="access")
    tables = bundle["tables"]
    assert isinstance(tables, dict) and len(tables["access_profiles"]) == 1
