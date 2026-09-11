"""Reporting grouped counts."""

from helpers_reporting import make_pack, make_section
from rookery.report_counts import (
    distributions_by_channel,
    figures_by_unit,
    packs_by_kind,
    sections_by_owner,
)
from rookery.report_figures import record_figure
from rookery.store import Store


def test_packs_by_kind(store: Store) -> None:
    make_pack(store)
    rows = packs_by_kind(store)
    assert [(row.kind, row.packs, row.published) for row in rows] == [("annual", 1, 0)]


def test_sections_by_owner(store: Store) -> None:
    make_section(store)
    rows = sections_by_owner(store)
    assert [(row.owner, row.open_sections) for row in rows] == [("bea", 1)]


def test_figures_by_unit(store: Store) -> None:
    pack = make_pack(store)
    record_figure(
        store,
        actor="ada",
        pack_slug=pack.slug,
        label="released",
        value=1,
        unit="count",
        source="register",
    )
    rows = figures_by_unit(store)
    assert [(row.unit, row.figures, row.verified) for row in rows] == [("count", 1, 0)]


def test_distributions_by_channel_empty(store: Store) -> None:
    assert distributions_by_channel(store) == []
