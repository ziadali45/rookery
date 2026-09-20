"""Reporting grouped counts."""

from helpers_reporting import make_pack
from rookery.report_counts import packs_by_kind
from rookery.store import Store


def test_packs_by_kind(store: Store) -> None:
    make_pack(store)
    rows = packs_by_kind(store)
    assert [(row.kind, row.packs, row.published) for row in rows] == [("annual", 1, 0)]
