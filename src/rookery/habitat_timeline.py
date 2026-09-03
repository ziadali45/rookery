"""One chronological view of everything recorded in a zone."""

from __future__ import annotations

from dataclasses import dataclass

from rookery.grounds_zones import get_zone
from rookery.records import DictRecord, list_records
from rookery.store import Store
from rookery.validation import require_positive_int


@dataclass(frozen=True)
class ZoneEvent(DictRecord):
    occurred_on: str
    kind: str
    detail: str


def zone_timeline(store: Store, zone_slug: str, *, limit: int = 100) -> list[ZoneEvent]:
    get_zone(store, zone_slug)
    require_positive_int(limit, field="limit")
    return list_records(
        store.connection,
        ZoneEvent,
        "SELECT occurred_on, kind, detail FROM ("
        " SELECT water_tests.tested_on AS occurred_on, 'water-test' AS kind,"
        "  'pH ' || water_tests.ph_milli || ' verdict ' ||"
        "  CASE WHEN water_tests.ph_milli BETWEEN 6500 AND 8500"
        "   AND water_tests.dissolved_oxygen_milli >= 5000"
        "   AND water_tests.ammonia_milli <= 500"
        "  THEN 'pass' ELSE 'fail' END AS detail"
        " FROM water_tests JOIN grounds_zones"
        "  ON grounds_zones.id = water_tests.zone_id"
        " WHERE grounds_zones.slug = ?"
        " UNION ALL"
        " SELECT tree_surveys.surveyed_on, 'tree-survey',"
        "  tree_surveys.tree_count || ' trees, ' || tree_surveys.dead_count"
        "  || ' dead, ' || tree_surveys.condition"
        " FROM tree_surveys JOIN grounds_zones"
        "  ON grounds_zones.id = tree_surveys.zone_id"
        " WHERE grounds_zones.slug = ?"
        " UNION ALL"
        " SELECT invasive_control.treated_on, 'invasive-treatment',"
        "  invasive_control.species_name || ' ' || invasive_control.method"
        "  || ' ' || invasive_control.area_sqm || 'sqm '"
        "  || invasive_control.status"
        " FROM invasive_control JOIN grounds_zones"
        "  ON grounds_zones.id = invasive_control.zone_id"
        " WHERE grounds_zones.slug = ?"
        " UNION ALL"
        " SELECT substr(trap_captures.captured_at, 1, 10), 'trap-capture',"
        "  camera_traps.slug || ' ' ||"
        "  COALESCE(species.slug, 'unidentified') || ' x'"
        "  || trap_captures.individual_count"
        " FROM trap_captures"
        " JOIN camera_traps ON camera_traps.id = trap_captures.trap_id"
        " JOIN grounds_zones ON grounds_zones.id = camera_traps.zone_id"
        " LEFT JOIN species ON species.id = trap_captures.species_id"
        " WHERE grounds_zones.slug = ?"
        ") ORDER BY occurred_on DESC, kind LIMIT ?",
        (zone_slug, zone_slug, zone_slug, zone_slug, limit),
    )
