"""Water alerts: latest verdict per wet zone, stale testing flagged."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rookery.records import DictRecord, list_records
from rookery.store import Store

STALE_AFTER_DAYS = 30


@dataclass(frozen=True)
class WaterAlert(DictRecord):
    zone_slug: str
    kind: str
    last_tested_on: str | None
    verdict: str
    days_since: int | None
    alert: str


def water_alerts(store: Store, *, as_of: date) -> list[WaterAlert]:
    """One row per pond/wetland zone: failing, stale, or clear.

    A zone never tested is stale, not clear: absence of evidence is
    reported as its own alert instead of a silent pass.
    """
    return list_records(
        store.connection,
        WaterAlert,
        "SELECT grounds_zones.slug AS zone_slug, grounds_zones.kind,"
        " latest.tested_on AS last_tested_on,"
        " COALESCE(latest.verdict, 'untested') AS verdict,"
        " CAST(julianday(?) - julianday(latest.tested_on) AS INTEGER) AS days_since,"
        " CASE WHEN latest.id IS NULL THEN 'stale'"
        " WHEN latest.verdict = 'fail' THEN 'failing'"
        " WHEN julianday(?) - julianday(latest.tested_on) > ? THEN 'stale'"
        " ELSE 'clear' END AS alert"
        " FROM grounds_zones"
        " LEFT JOIN ("
        "  SELECT water_tests.*, CASE WHEN ph_milli BETWEEN 6500 AND 8500"
        "   AND dissolved_oxygen_milli >= 5000 AND ammonia_milli <= 500"
        "   THEN 'pass' ELSE 'fail' END AS verdict"
        "  FROM water_tests"
        "  WHERE water_tests.id = (SELECT latest.id FROM water_tests latest"
        "   WHERE latest.zone_id = water_tests.zone_id"
        "   ORDER BY latest.tested_on DESC, latest.id DESC LIMIT 1)"
        " ) latest ON latest.zone_id = grounds_zones.id"
        " WHERE grounds_zones.kind IN ('pond', 'wetland')"
        " AND grounds_zones.status != 'closed'"
        " ORDER BY alert DESC, grounds_zones.slug",
        (as_of.isoformat(), as_of.isoformat(), STALE_AFTER_DAYS),
    )


def failing_water_zones(store: Store, *, as_of: date) -> list[WaterAlert]:
    return [row for row in water_alerts(store, as_of=as_of) if row.alert != "clear"]


@dataclass(frozen=True)
class WaterVerdictCount(DictRecord):
    zone_slug: str
    tests: int
    passes: int
    fails: int
    last_tested_on: str


@dataclass(frozen=True)
class LatestWaterTest(DictRecord):
    zone_slug: str
    tested_on: str
    ph_milli: int
    verdict: str


def latest_water_tests(store: Store) -> list[LatestWaterTest]:
    """Newest test per wet zone; zones never tested are absent here
    and surface as stale in :func:`water_alerts` instead."""
    return list_records(
        store.connection,
        LatestWaterTest,
        "SELECT grounds_zones.slug AS zone_slug, latest.tested_on,"
        " latest.ph_milli,"
        " CASE WHEN latest.ph_milli BETWEEN 6500 AND 8500"
        "  AND latest.dissolved_oxygen_milli >= 5000"
        "  AND latest.ammonia_milli <= 500"
        " THEN 'pass' ELSE 'fail' END AS verdict"
        " FROM grounds_zones"
        " JOIN water_tests latest ON latest.zone_id = grounds_zones.id"
        " WHERE grounds_zones.kind IN ('pond', 'wetland')"
        " AND grounds_zones.status != 'closed'"
        " AND latest.id = (SELECT newest.id FROM water_tests newest"
        "  WHERE newest.zone_id = grounds_zones.id"
        "  ORDER BY newest.tested_on DESC, newest.id DESC LIMIT 1)"
        " ORDER BY grounds_zones.slug",
    )


def water_verdict_counts(store: Store) -> list[WaterVerdictCount]:
    """Pass/fail history per wet zone, thresholds applied in SQL."""
    return list_records(
        store.connection,
        WaterVerdictCount,
        "SELECT grounds_zones.slug AS zone_slug, COUNT(*) AS tests,"
        " SUM(water_tests.ph_milli BETWEEN 6500 AND 8500"
        "  AND water_tests.dissolved_oxygen_milli >= 5000"
        "  AND water_tests.ammonia_milli <= 500) AS passes,"
        " SUM(NOT (water_tests.ph_milli BETWEEN 6500 AND 8500"
        "  AND water_tests.dissolved_oxygen_milli >= 5000"
        "  AND water_tests.ammonia_milli <= 500)) AS fails,"
        " MAX(water_tests.tested_on) AS last_tested_on"
        " FROM water_tests"
        " JOIN grounds_zones ON grounds_zones.id = water_tests.zone_id"
        " GROUP BY grounds_zones.slug"
        " ORDER BY fails DESC, grounds_zones.slug",
    )
