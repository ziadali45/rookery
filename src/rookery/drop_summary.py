"""Headline counts across file drops."""

from __future__ import annotations

from dataclasses import dataclass

from rookery.records import DictRecord, row_record
from rookery.store import Store


@dataclass(frozen=True)
class DropSummary(DictRecord):
    channels: int
    files: int
    awaiting: int
    rejected: int
    processed: int
    errors_unresolved: int
    rows_accepted: int


def drop_summary(store: Store) -> DropSummary:
    row = store.connection.execute(
        "SELECT"
        " (SELECT COUNT(*) FROM drop_channels WHERE status = 'active') AS channels,"
        " (SELECT COUNT(*) FROM drop_files) AS files,"
        " (SELECT COUNT(*) FROM drop_files WHERE status = 'received') AS awaiting,"
        " (SELECT COUNT(*) FROM drop_files WHERE status = 'rejected') AS rejected,"
        " (SELECT COUNT(*) FROM drop_files WHERE status = 'processed') AS processed,"
        " (SELECT COUNT(*) FROM drop_file_errors WHERE resolved = 0) AS errors_unresolved,"
        " (SELECT COALESCE(SUM(rows_accepted), 0) FROM drop_files) AS rows_accepted"
    ).fetchone()
    return row_record(DropSummary, row)
