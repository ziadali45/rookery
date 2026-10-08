"""Water quality tests for pond and wetland zones.

Measurements are exact milli-units. The verdict is derived from
declared thresholds on every read, never stored, so a threshold
change re-judges history instead of leaving stale labels.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from rookery.errors import InvalidInputError, StateTransitionError
from rookery.grounds_zones import ZONES, get_zone
from rookery.records import DictRecord, fetch_record, list_records
from rookery.store import Store, create_child_row, fetch_by_slug
from rookery.validation import require_actor, require_non_negative_int, require_range

PH_LOW_MILLI = 6500
PH_HIGH_MILLI = 8500
OXYGEN_MIN_MILLI = 5000
AMMONIA_MAX_MILLI = 500
WATER_VERDICTS = ("pass", "fail")

_SELECT = (
    "SELECT water_tests.id, grounds_zones.slug AS zone_slug, water_tests.tested_on,"
    " water_tests.ph_milli, water_tests.dissolved_oxygen_milli,"
    " water_tests.ammonia_milli, water_tests.temperature_milli_c,"
    " people.slug AS tested_by_slug, water_tests.notes, water_tests.created_at,"
    " CASE WHEN water_tests.ph_milli BETWEEN 6500 AND 8500"
    " AND water_tests.dissolved_oxygen_milli >= 5000"
    " AND water_tests.ammonia_milli <= 500 THEN 'pass' ELSE 'fail' END AS verdict"
    " FROM water_tests"
    " JOIN grounds_zones ON grounds_zones.id = water_tests.zone_id"
    " JOIN people ON people.id = water_tests.tested_by_id"
)


@dataclass(frozen=True)
class WaterTest(DictRecord):
    id: int
    zone_slug: str
    tested_on: str
    ph_milli: int
    dissolved_oxygen_milli: int
    ammonia_milli: int
    temperature_milli_c: int
    tested_by_slug: str
    notes: str
    created_at: str
    verdict: str


def record_water_test(
    store: Store,
    *,
    actor: str,
    zone_slug: str,
    tested_on: date,
    ph_milli: int,
    dissolved_oxygen_milli: int,
    ammonia_milli: int,
    temperature_milli_c: int,
    tested_by_slug: str,
    notes: str = "",
    now: datetime | None = None,
) -> WaterTest:
    actor = require_actor(actor)
    require_range(ph_milli, field="ph_milli", low=0, high=14000)
    require_non_negative_int(dissolved_oxygen_milli, field="dissolved_oxygen_milli")
    require_non_negative_int(ammonia_milli, field="ammonia_milli")
    require_range(temperature_milli_c, field="temperature_milli_c", low=-50000, high=60000)

    def check(conn: sqlite3.Connection) -> dict[str, object]:
        zone = ZONES.require_row(conn, zone_slug)
        if str(zone["status"]) == "closed":
            raise StateTransitionError(f"grounds zone {zone_slug} is closed")
        if str(zone["kind"]) not in ("pond", "wetland"):
            raise InvalidInputError(
                f"water tests need a pond or wetland zone; {zone_slug} is {zone['kind']}"
            )
        tester = fetch_by_slug(conn, "people", tested_by_slug, label="person")
        return {"zone_id": int(zone["id"]), "tested_by_id": int(tester["id"])}

    row_id = create_child_row(
        store,
        "water_tests",
        {
            "tested_on": tested_on.isoformat(),
            "ph_milli": ph_milli,
            "dissolved_oxygen_milli": dissolved_oxygen_milli,
            "ammonia_milli": ammonia_milli,
            "temperature_milli_c": temperature_milli_c,
            "notes": notes.strip(),
        },
        actor=actor,
        action="water:test",
        entity="grounds_zone",
        entity_id=zone_slug,
        detail=f"ph_milli={ph_milli} ammonia_milli={ammonia_milli}",
        now=now,
        check=check,
    )
    return fetch_record(
        store.connection,
        WaterTest,
        f"{_SELECT} WHERE water_tests.id = ?",
        (row_id,),
        label="water test",
        key=row_id,
    )


def list_water_tests(
    store: Store, *, zone_slug: str | None = None, verdict: str | None = None
) -> list[WaterTest]:
    if zone_slug is not None:
        get_zone(store, zone_slug)
    if verdict is not None and verdict not in WATER_VERDICTS:
        raise InvalidInputError(f"verdict must be one of: pass, fail; got {verdict!r}")
    return list_records(
        store.connection,
        WaterTest,
        # _SELECT is a module constant; filter values stay bound.
        f"SELECT * FROM ({_SELECT})"  # noqa: S608  # nosec B608
        " WHERE (? IS NULL OR zone_slug = ?) AND (? IS NULL OR verdict = ?)"
        " ORDER BY tested_on DESC, id DESC",
        (zone_slug, zone_slug, verdict, verdict),
    )
