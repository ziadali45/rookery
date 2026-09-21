"""Trap reporting: captures by species and zone, low batteries."""

from __future__ import annotations

from dataclasses import dataclass

from rookery.records import DictRecord, list_records
from rookery.store import Store
from rookery.validation import require_range


@dataclass(frozen=True)
class CaptureSummary(DictRecord):
    species_slug: str
    captures: int
    individuals: int
    certain_captures: int
    last_captured_at: str


@dataclass(frozen=True)
class LowBatteryTrap(DictRecord):
    slug: str
    zone_slug: str
    battery_percent: int
    deployed_on: str


def capture_summary(store: Store) -> list[CaptureSummary]:
    """Identified captures only; unidentified stay visible in lists."""
    return list_records(
        store.connection,
        CaptureSummary,
        "SELECT species.slug AS species_slug, COUNT(*) AS captures,"
        " SUM(trap_captures.individual_count) AS individuals,"
        " SUM(trap_captures.confidence = 'certain') AS certain_captures,"
        " MAX(trap_captures.captured_at) AS last_captured_at"
        " FROM trap_captures"
        " JOIN species ON species.id = trap_captures.species_id"
        " GROUP BY species.slug"
        " ORDER BY individuals DESC, species.slug",
    )


def low_battery_traps(store: Store, *, threshold_percent: int = 25) -> list[LowBatteryTrap]:
    require_range(threshold_percent, field="threshold_percent", low=0, high=100)
    return list_records(
        store.connection,
        LowBatteryTrap,
        "SELECT camera_traps.slug, grounds_zones.slug AS zone_slug,"
        " camera_traps.battery_percent, camera_traps.deployed_on"
        " FROM camera_traps"
        " JOIN grounds_zones ON grounds_zones.id = camera_traps.zone_id"
        " WHERE camera_traps.status = 'deployed'"
        " AND camera_traps.battery_percent IS NOT NULL"
        " AND camera_traps.battery_percent <= ?"
        " ORDER BY camera_traps.battery_percent, camera_traps.slug",
        (threshold_percent,),
    )
