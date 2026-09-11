"""Drops exchange group."""

from helpers_drops import make_channel
from rookery.exchange import export_bundle, group_tables
from rookery.store import Store


def test_drops_group_exports_channels(store: Store) -> None:
    make_channel(store)
    assert group_tables("drops")[0] == "drop_channels"
    bundle = export_bundle(store, group="drops")
    tables = bundle["tables"]
    assert isinstance(tables, dict) and len(tables["drop_channels"]) == 1
