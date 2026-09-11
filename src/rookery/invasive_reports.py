"""Invasive follow-up queue and open-case area by zone."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.records import DictRecord, list_records
from rookery.store import Store


@dataclass(frozen=True)
class InvasiveFollowUp(DictRecord):
    id: int
    zone_slug: str
    species_name: str
    status: str
    follow_up_due_on: str
    days_overdue: int
    area_sqm: int


@dataclass(frozen=True)
class InvasiveZoneLoad(DictRecord):
    zone_slug: str
    open_cases: int
    open_area_sqm: int
    cleared_cases: int


def overdue_follow_ups(store: Store, *, as_of: date) -> list[InvasiveFollowUp]:
    return list_records(
        store.connection,
        InvasiveFollowUp,
        "SELECT invasive_control.id, grounds_zones.slug AS zone_slug,"
        " invasive_control.species_name, invasive_control.status,"
        " invasive_control.follow_up_due_on,"
        " CAST(julianday(?) - julianday(invasive_control.follow_up_due_on)"
        " AS INTEGER) AS days_overdue, invasive_control.area_sqm"
        " FROM invasive_control"
        " JOIN grounds_zones ON grounds_zones.id = invasive_control.zone_id"
        " WHERE invasive_control.status != 'cleared'"
        " AND invasive_control.follow_up_due_on < ?"
        " ORDER BY invasive_control.follow_up_due_on, invasive_control.id",
        (as_of.isoformat(), as_of.isoformat()),
    )


@dataclass(frozen=True)
class InvasiveMethodLoad(DictRecord):
    method: str
    cases: int
    cleared: int
    area_sqm: int


def invasive_by_method(store: Store) -> list[InvasiveMethodLoad]:
    return list_records(
        store.connection,
        InvasiveMethodLoad,
        "SELECT method, COUNT(*) AS cases,"
        " SUM(status = 'cleared') AS cleared,"
        " SUM(area_sqm) AS area_sqm"
        " FROM invasive_control GROUP BY method"
        " ORDER BY area_sqm DESC, method",
    )


@dataclass(frozen=True)
class InvasiveSpeciesLoad(DictRecord):
    species_name: str
    cases: int
    open_cases: int
    zones: int
    area_sqm: int


def invasive_by_species(store: Store) -> list[InvasiveSpeciesLoad]:
    return list_records(
        store.connection,
        InvasiveSpeciesLoad,
        "SELECT species_name, COUNT(*) AS cases,"
        " SUM(status != 'cleared') AS open_cases,"
        " COUNT(DISTINCT zone_id) AS zones,"
        " SUM(area_sqm) AS area_sqm"
        " FROM invasive_control GROUP BY species_name"
        " ORDER BY open_cases DESC, area_sqm DESC, species_name",
    )


def invasive_zone_load(store: Store) -> list[InvasiveZoneLoad]:
    return list_records(
        store.connection,
        InvasiveZoneLoad,
        "SELECT grounds_zones.slug AS zone_slug,"
        " SUM(invasive_control.status != 'cleared') AS open_cases,"
        " COALESCE(SUM(CASE WHEN invasive_control.status != 'cleared'"
        "  THEN invasive_control.area_sqm END), 0) AS open_area_sqm,"
        " SUM(invasive_control.status = 'cleared') AS cleared_cases"
        " FROM invasive_control"
        " JOIN grounds_zones ON grounds_zones.id = invasive_control.zone_id"
        " GROUP BY grounds_zones.slug"
        " ORDER BY open_area_sqm DESC, grounds_zones.slug",
    )
