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


@dataclass(frozen=True)
class ZoneLoad(DictRecord):
    zone_slug: str
    kind: str
    status: str
    deployed_traps: int
    open_invasive_cases: int
    water_tests: int
    tree_surveys: int


def zone_load(store: Store) -> list[ZoneLoad]:
    """Monitoring load per zone across every habitat subsystem."""
    return list_records(
        store.connection,
        ZoneLoad,
        "SELECT grounds_zones.slug AS zone_slug, grounds_zones.kind,"
        " grounds_zones.status,"
        " (SELECT COUNT(*) FROM camera_traps"
        "  WHERE camera_traps.zone_id = grounds_zones.id"
        "  AND camera_traps.status = 'deployed') AS deployed_traps,"
        " (SELECT COUNT(*) FROM invasive_control"
        "  WHERE invasive_control.zone_id = grounds_zones.id"
        "  AND invasive_control.status != 'cleared')"
        " AS open_invasive_cases,"
        " (SELECT COUNT(*) FROM water_tests"
        "  WHERE water_tests.zone_id = grounds_zones.id) AS water_tests,"
        " (SELECT COUNT(*) FROM tree_surveys"
        "  WHERE tree_surveys.zone_id = grounds_zones.id) AS tree_surveys"
        " FROM grounds_zones"
        " ORDER BY deployed_traps + open_invasive_cases DESC,"
        " grounds_zones.slug",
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
