"""Reporting grouped counts."""

from helpers_reporting import make_pack, make_section
from rookery.report_counts import packs_by_kind, sections_by_owner
from rookery.store import Store


def test_packs_by_kind(store: Store) -> None:
    make_pack(store)
    rows = packs_by_kind(store)
    assert [(row.kind, row.packs, row.published) for row in rows] == [("annual", 1, 0)]


def test_sections_by_owner(store: Store) -> None:
    make_section(store)
    rows = sections_by_owner(store)
    assert [(row.owner, row.open_sections) for row in rows] == [("bea", 1)]
