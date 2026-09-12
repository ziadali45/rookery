from datetime import date

from helpers_habitat import make_invasive_case, make_trap, make_water_test
from rookery.camera_traps import record_battery
from rookery.habitat_summary import habitat_summary
from rookery.store import Store


def test_habitat_summary_counts(store: Store) -> None:
    make_water_test(store, ammonia_milli=900)
    make_invasive_case(store)
    trap = make_trap(store)
    record_battery(store, actor="ada", slug=trap.slug, battery_percent=10)
    summary = habitat_summary(store, as_of=date(2026, 7, 15))
    assert summary.zones == 1 and summary.active_zones == 1
    assert summary.total_area_sqm == 2400
    assert summary.wet_zones_alerting == 1
    assert summary.invasive_follow_ups_overdue == 1
    assert summary.traps_deployed == 1 and summary.traps_low_battery == 1
    assert summary.captures == 0 and summary.tree_surveys_overdue == 0
