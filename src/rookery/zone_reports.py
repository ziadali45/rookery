"""Grounds area by zone kind, for land management reviews."""

from __future__ import annotations

from dataclasses import dataclass

from rookery.records import DictRecord, list_records
from rookery.store import Store


@dataclass(frozen=True)
class ZoneKindArea(DictRecord):
    kind: str
    zones: int
    active_zones: int
    area_sqm: int


@dataclass(frozen=True)
class ZoneStatusArea(DictRecord):
    status: str
    zones: int
    area_sqm: int


def zone_area_by_status(store: Store) -> list[ZoneStatusArea]:
    return list_records(
        store.connection,
        ZoneStatusArea,
        "SELECT status, COUNT(*) AS zones, SUM(area_sqm) AS area_sqm"
        " FROM grounds_zones GROUP BY status"
        " ORDER BY area_sqm DESC, status",
    )


def zone_area_by_kind(store: Store) -> list[ZoneKindArea]:
    return list_records(
        store.connection,
        ZoneKindArea,
        "SELECT kind, COUNT(*) AS zones,"
        " SUM(status = 'active') AS active_zones,"
        " SUM(area_sqm) AS area_sqm"
        " FROM grounds_zones GROUP BY kind"
        " ORDER BY area_sqm DESC, kind",
    )
