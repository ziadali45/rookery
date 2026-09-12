"""Habitat headline counts for the daily board."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.invasive_reports import overdue_follow_ups
from rookery.records import DictRecord, fetch_record
from rookery.store import Store
from rookery.trap_reports import low_battery_traps
from rookery.tree_reports import tree_surveys_due
from rookery.water_reports import water_alerts


@dataclass(frozen=True)
class HabitatSummary(DictRecord):
    zones: int
    active_zones: int
    total_area_sqm: int
    wet_zones_alerting: int
    tree_surveys_overdue: int
    invasive_follow_ups_overdue: int
    traps_deployed: int
    traps_low_battery: int
    captures: int


def habitat_summary(store: Store, *, as_of: date) -> HabitatSummary:
    counts = fetch_record(
        store.connection,
        _Counts,
        "SELECT (SELECT COUNT(*) FROM grounds_zones) AS zones,"
        " (SELECT COUNT(*) FROM grounds_zones WHERE status = 'active')"
        " AS active_zones,"
        " (SELECT COALESCE(SUM(area_sqm), 0) FROM grounds_zones)"
        " AS total_area_sqm,"
        " (SELECT COUNT(*) FROM camera_traps WHERE status = 'deployed')"
        " AS traps_deployed,"
        " (SELECT COUNT(*) FROM trap_captures) AS captures",
        (),
        label="habitat summary",
        key="summary",
    )
    return HabitatSummary(
        zones=counts.zones,
        active_zones=counts.active_zones,
        total_area_sqm=counts.total_area_sqm,
        wet_zones_alerting=sum(
            1 for row in water_alerts(store, as_of=as_of) if row.alert != "clear"
        ),
        tree_surveys_overdue=sum(
            1 for row in tree_surveys_due(store, as_of=as_of, within_days=0) if row.days_overdue > 0
        ),
        invasive_follow_ups_overdue=len(overdue_follow_ups(store, as_of=as_of)),
        traps_deployed=counts.traps_deployed,
        traps_low_battery=len(low_battery_traps(store)),
        captures=counts.captures,
    )


@dataclass(frozen=True)
class _Counts(DictRecord):
    zones: int
    active_zones: int
    total_area_sqm: int
    traps_deployed: int
    captures: int
