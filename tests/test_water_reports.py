from datetime import date

from helpers_habitat import make_water_test, make_zone
from rookery.store import Store
from rookery.water_reports import (
    failing_water_zones,
    latest_water_tests,
    water_alerts,
    water_verdict_counts,
)


def test_water_alerts_latest_verdict_and_staleness(store: Store) -> None:
    make_water_test(store, tested_on=date(2026, 6, 1))
    make_zone(store, name="South Wetland", kind="wetland")
    make_zone(store, name="High Meadow", kind="meadow")
    rows = water_alerts(store, as_of=date(2026, 6, 20))
    by_slug = {row.zone_slug: row for row in rows}
    assert set(by_slug) == {"north-pond", "south-wetland"}
    assert by_slug["north-pond"].alert == "clear"
    assert by_slug["north-pond"].days_since == 19
    assert by_slug["south-wetland"].alert == "stale"
    assert by_slug["south-wetland"].verdict == "untested"
    stale = water_alerts(store, as_of=date(2026, 8, 1))
    assert {row.zone_slug: row.alert for row in stale}["north-pond"] == "stale"


def test_failing_latest_test_alerts(store: Store) -> None:
    make_water_test(store, tested_on=date(2026, 6, 1))
    make_water_test(store, tested_on=date(2026, 6, 10), ammonia_milli=900)
    alerts = failing_water_zones(store, as_of=date(2026, 6, 15))
    assert [(row.zone_slug, row.alert) for row in alerts] == [("north-pond", "failing")]
    make_water_test(store, tested_on=date(2026, 6, 12))
    assert failing_water_zones(store, as_of=date(2026, 6, 15)) == []


def test_water_verdict_counts(store: Store) -> None:
    make_water_test(store, tested_on=date(2026, 6, 1))
    make_water_test(store, tested_on=date(2026, 6, 10), ammonia_milli=900)
    rows = water_verdict_counts(store)
    assert [(row.zone_slug, row.tests, row.passes, row.fails) for row in rows] == [
        ("north-pond", 2, 1, 1)
    ]
    assert rows[0].last_tested_on == "2026-06-10"
    latest = latest_water_tests(store)
    assert [(row.zone_slug, row.tested_on, row.verdict) for row in latest] == [
        ("north-pond", "2026-06-10", "fail")
    ]
