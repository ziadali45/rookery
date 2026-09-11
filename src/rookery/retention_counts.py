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


@dataclass(frozen=True)
class RunStatusCount(DictRecord):
    status: str
    runs: int
    items_done: int


def runs_by_status(store: Store) -> list[RunStatusCount]:
    return list_records(
        store.connection,
        RunStatusCount,
        "SELECT status, COUNT(*) AS runs,"
        " COALESCE(SUM(items_done), 0) AS items_done"
        " FROM archival_runs GROUP BY status ORDER BY status",
    )


@dataclass(frozen=True)
class ItemOutcomeCount(DictRecord):
    outcome: str
    items: int


def items_by_outcome(store: Store) -> list[ItemOutcomeCount]:
    return list_records(
        store.connection,
        ItemOutcomeCount,
        "SELECT outcome, COUNT(*) AS items FROM archival_items GROUP BY outcome ORDER BY outcome",
    )


@dataclass(frozen=True)
class DisposalMethodCount(DictRecord):
    method: str
    disposals: int


def disposals_by_method(store: Store) -> list[DisposalMethodCount]:
    return list_records(
        store.connection,
        DisposalMethodCount,
        "SELECT method, COUNT(*) AS disposals FROM disposal_records"
        " GROUP BY method ORDER BY method",
    )
