"""Reporting exchange group."""

from helpers_reporting import make_pack, make_section
from rookery.exchange import export_bundle, group_tables
from rookery.store import Store


def test_reporting_group_exports_packs(store: Store) -> None:
    make_pack(store)
    make_section(store)
    assert group_tables("reporting")[0] == "report_packs"
    bundle = export_bundle(store, group="reporting")
    tables = bundle["tables"]
    assert isinstance(tables, dict)
    assert len(tables["report_packs"]) == 1 and len(tables["report_sections"]) == 1
