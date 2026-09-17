"""Grouped counts for retention."""

from __future__ import annotations

from dataclasses import dataclass

from rookery.records import DictRecord, list_records
from rookery.store import Store


@dataclass(frozen=True)
class PolicyClassCount(DictRecord):
    record_class: str
    policies: int
    active: int


def policies_by_class(store: Store) -> list[PolicyClassCount]:
    return list_records(
        store.connection,
        PolicyClassCount,
        "SELECT record_class, COUNT(*) AS policies,"
        " COALESCE(SUM(status = 'active'), 0) AS active"
        " FROM retention_policies GROUP BY record_class ORDER BY record_class",
    )
