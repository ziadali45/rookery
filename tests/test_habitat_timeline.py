from datetime import datetime, timezone

UTC = timezone.utc

from helpers_habitat import make_invasive_case, make_trap, make_water_test
from rookery.habitat_timeline import zone_timeline
from rookery.store import Store
from rookery.trap_captures import record_capture


def test_zone_timeline_unions_sources(store: Store) -> None:
    make_water_test(store)
    make_invasive_case(store)
    trap = make_trap(store)
    record_capture(
        store,
        actor="ada",
        trap_slug=trap.slug,
        captured_at=datetime(2026, 6, 20, 3, 15, tzinfo=UTC),
        confidence="possible",
        now=datetime(2026, 7, 1, tzinfo=UTC),
    )
    events = zone_timeline(store, "north-pond")
    assert [(row.occurred_on, row.kind) for row in events] == [
        ("2026-06-20", "trap-capture"),
        ("2026-06-01", "invasive-treatment"),
        ("2026-06-01", "water-test"),
    ]
    assert "verdict pass" in events[2].detail
    assert zone_timeline(store, "north-pond", limit=1)[0].kind == "trap-capture"
