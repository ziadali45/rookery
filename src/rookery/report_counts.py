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
