"""Grouped counts for file drops."""

from __future__ import annotations

from dataclasses import dataclass

from rookery.records import DictRecord, list_records
from rookery.store import Store


@dataclass(frozen=True)
class ChannelKindCount(DictRecord):
    kind: str
    channels: int
    active: int


def channels_by_kind(store: Store) -> list[ChannelKindCount]:
    return list_records(
        store.connection,
        ChannelKindCount,
        "SELECT kind, COUNT(*) AS channels,"
        " COALESCE(SUM(status = 'active'), 0) AS active"
        " FROM drop_channels GROUP BY kind ORDER BY kind",
    )
