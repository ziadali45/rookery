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


@dataclass(frozen=True)
class ZoneCaptures(DictRecord):
    zone_slug: str
    traps: int
    captures: int
    individuals: int


def captures_by_zone(store: Store) -> list[ZoneCaptures]:
    return list_records(
        store.connection,
        ZoneCaptures,
        "SELECT grounds_zones.slug AS zone_slug,"
        " COUNT(DISTINCT camera_traps.id) AS traps,"
        " COUNT(trap_captures.id) AS captures,"
        " COALESCE(SUM(trap_captures.individual_count), 0) AS individuals"
        " FROM grounds_zones"
        " JOIN camera_traps ON camera_traps.zone_id = grounds_zones.id"
        " LEFT JOIN trap_captures ON trap_captures.trap_id = camera_traps.id"
        " GROUP BY grounds_zones.slug"
        " ORDER BY individuals DESC, grounds_zones.slug",
    )


@dataclass(frozen=True)
class TrapStatusCount(DictRecord):
    status: str
    traps: int


@dataclass(frozen=True)
class CaptureConfidenceCount(DictRecord):
    confidence: str
    captures: int
    identified: int


def captures_by_confidence(store: Store) -> list[CaptureConfidenceCount]:
    return list_records(
        store.connection,
        CaptureConfidenceCount,
        "SELECT confidence, COUNT(*) AS captures,"
        " SUM(species_id IS NOT NULL) AS identified"
        " FROM trap_captures GROUP BY confidence"
        " ORDER BY captures DESC, confidence",
    )


def traps_by_status(store: Store) -> list[TrapStatusCount]:
    return list_records(
        store.connection,
        TrapStatusCount,
        "SELECT status, COUNT(*) AS traps FROM camera_traps"
        " GROUP BY status ORDER BY traps DESC, status",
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
