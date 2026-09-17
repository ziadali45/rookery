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


@dataclass(frozen=True)
class FileStatusCount(DictRecord):
    status: str
    files: int
    bytes_total: int


def files_by_status(store: Store) -> list[FileStatusCount]:
    return list_records(
        store.connection,
        FileStatusCount,
        "SELECT status, COUNT(*) AS files,"
        " COALESCE(SUM(byte_size), 0) AS bytes_total"
        " FROM drop_files GROUP BY status ORDER BY status",
    )
