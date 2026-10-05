"""End-to-end habitat flow across zones, water, traps, and reports."""

from __future__ import annotations

from datetime import date, datetime, timezone

UTC = timezone.utc

from helpers_habitat import make_invasive_case, make_trap, make_tree_survey, make_water_test
from rookery.camera_traps import change_trap_status, record_battery
from rookery.compliance_calendar import compliance_calendar
from rookery.habitat_summary import habitat_summary
from rookery.habitat_timeline import zone_timeline
from rookery.invasive_control import change_case_status
from rookery.store import Store
from rookery.trap_captures import record_capture
from rookery.trap_reports import capture_summary, low_battery_traps
from rookery.water_reports import water_alerts


def test_habitat_flow(store: Store) -> None:
    make_water_test(store, ammonia_milli=900)
    assert water_alerts(store, as_of=date(2026, 6, 15))[0].alert == "failing"
    make_water_test(store, tested_on=date(2026, 6, 20))
    assert water_alerts(store, as_of=date(2026, 6, 21))[0].alert == "clear"

    case = make_invasive_case(store)
    change_case_status(store, actor="ada", case_id=case.id, new_status="monitoring")
    make_tree_survey(store)
    trap = make_trap(store)
    record_capture(
        store,
        actor="ada",
        trap_slug=trap.slug,
        captured_at=datetime(2026, 6, 20, 3, 15, tzinfo=UTC),
        confidence="possible",
        now=datetime(2026, 7, 1, tzinfo=UTC),
    )
    record_battery(store, actor="ada", slug=trap.slug, battery_percent=15)
    assert [row.slug for row in low_battery_traps(store)] == ["pond-cam-one"]
    assert capture_summary(store) == []

    summary = habitat_summary(store, as_of=date(2026, 7, 15))
    assert summary.zones == 2
    assert summary.invasive_follow_ups_overdue == 1
    assert summary.traps_low_battery == 1
    assert summary.captures == 1

    kinds = {
        row.kind for row in compliance_calendar(store, as_of=date(2026, 7, 15), within_days=365)
    }
    assert {"tree-survey-due", "invasive-follow-up"} <= kinds
    assert zone_timeline(store, "north-pond")[0].kind == "trap-capture"

    change_trap_status(store, actor="ada", slug=trap.slug, new_status="stored")
    assert low_battery_traps(store) == []
    change_case_status(
        store, actor="ada", case_id=case.id, new_status="cleared", on=date(2026, 7, 20)
    )
    assert habitat_summary(store, as_of=date(2026, 7, 21)).invasive_follow_ups_overdue == 0
