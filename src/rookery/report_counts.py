"""Grouped counts for reporting packs."""

from __future__ import annotations

from dataclasses import dataclass

from rookery.records import DictRecord, list_records
from rookery.store import Store


@dataclass(frozen=True)
class PackKindCount(DictRecord):
    kind: str
    packs: int
    published: int


def packs_by_kind(store: Store) -> list[PackKindCount]:
    return list_records(
        store.connection,
        PackKindCount,
        "SELECT kind, COUNT(*) AS packs,"
        " COALESCE(SUM(status = 'published'), 0) AS published"
        " FROM report_packs GROUP BY kind ORDER BY kind",
    )


@dataclass(frozen=True)
class SectionOwnerLoad(DictRecord):
    owner: str
    sections: int
    open_sections: int
    words: int


def sections_by_owner(store: Store) -> list[SectionOwnerLoad]:
    return list_records(
        store.connection,
        SectionOwnerLoad,
        "SELECT owner, COUNT(*) AS sections,"
        " COALESCE(SUM(status != 'final'), 0) AS open_sections,"
        " COALESCE(SUM(word_count), 0) AS words"
        " FROM report_sections GROUP BY owner ORDER BY owner",
    )


@dataclass(frozen=True)
class FigureUnitCount(DictRecord):
    unit: str
    figures: int
    verified: int


def figures_by_unit(store: Store) -> list[FigureUnitCount]:
    return list_records(
        store.connection,
        FigureUnitCount,
        "SELECT unit, COUNT(*) AS figures,"
        " COALESCE(SUM(verified_by != ''), 0) AS verified"
        " FROM report_figures GROUP BY unit ORDER BY unit",
    )


@dataclass(frozen=True)
class DistributionChannelCount(DictRecord):
    channel: str
    distributions: int
    copies: int


def distributions_by_channel(store: Store) -> list[DistributionChannelCount]:
    return list_records(
        store.connection,
        DistributionChannelCount,
        "SELECT channel, COUNT(*) AS distributions,"
        " COALESCE(SUM(copies), 0) AS copies"
        " FROM report_distributions GROUP BY channel ORDER BY channel",
    )
