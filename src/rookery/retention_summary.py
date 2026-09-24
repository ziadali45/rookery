"""Headline counts across retention."""

from __future__ import annotations

from dataclasses import dataclass

from rookery.records import DictRecord, row_record
from rookery.store import Store


@dataclass(frozen=True)
class RetentionSummary(DictRecord):
    policies: int
    active_holds: int
    runs_open: int
    items_pending: int
    items_archived: int
    disposals: int
    items_disposed: int


def retention_summary(store: Store) -> RetentionSummary:
    row = store.connection.execute(
        "SELECT"
        " (SELECT COUNT(*) FROM retention_policies WHERE status = 'active') AS policies,"
        " (SELECT COUNT(*) FROM retention_holds WHERE released_on IS NULL) AS active_holds,"
        " (SELECT COUNT(*) FROM archival_runs WHERE status IN ('planned','running'))"
        "  AS runs_open,"
        " (SELECT COUNT(*) FROM archival_items WHERE outcome = 'pending') AS items_pending,"
        " (SELECT COUNT(*) FROM archival_items WHERE outcome = 'archived') AS items_archived,"
        " (SELECT COUNT(*) FROM disposal_records) AS disposals,"
        " (SELECT COALESCE(SUM(items_count), 0) FROM disposal_records) AS items_disposed"
    ).fetchone()
    return row_record(RetentionSummary, row)
