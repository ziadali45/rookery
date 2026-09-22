"""Grouped counts for accessibility."""

from __future__ import annotations

from dataclasses import dataclass

from rookery.records import DictRecord, list_records
from rookery.store import Store


@dataclass(frozen=True)
class ProfileFormatCount(DictRecord):
    preferred_format: str
    profiles: int
    active: int


def profiles_by_format(store: Store) -> list[ProfileFormatCount]:
    return list_records(
        store.connection,
        ProfileFormatCount,
        "SELECT preferred_format, COUNT(*) AS profiles,"
        " COALESCE(SUM(status = 'active'), 0) AS active"
        " FROM access_profiles GROUP BY preferred_format"
        " ORDER BY preferred_format",
    )


@dataclass(frozen=True)
class RequestStatusCount(DictRecord):
    status: str
    requests: int


def requests_by_status(store: Store) -> list[RequestStatusCount]:
    return list_records(
        store.connection,
        RequestStatusCount,
        "SELECT status, COUNT(*) AS requests FROM access_requests GROUP BY status ORDER BY status",
    )
