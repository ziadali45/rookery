"""Reporting CSV exports."""

from helpers_reporting import make_pack
from rookery.exchange_csv import export_csv
from rookery.report_figures import record_figure
from rookery.store import Store


def test_reporting_csv(store: Store) -> None:
    pack = make_pack(store)
    record_figure(
        store,
        actor="ada",
        pack_slug=pack.slug,
        label="released",
        value=128,
        unit="count",
        source="register",
    )
    packs = export_csv(store, kind="report-packs").splitlines()
    assert packs[0].startswith("slug,name,kind") and "annual-report-2026" in packs[1]
    figures = export_csv(store, kind="report-figures").splitlines()
    assert "released,128,count" in figures[1]
