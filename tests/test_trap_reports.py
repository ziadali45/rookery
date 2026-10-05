from datetime import datetime, timezone

UTC = timezone.utc

from helpers_habitat import make_trap
from helpers_seed import make_species
from rookery.camera_traps import record_battery
from rookery.store import Store
from rookery.trap_captures import record_capture
from rookery.trap_reports import (
    capture_summary,
    captures_by_confidence,
    captures_by_zone,
    low_battery_traps,
    traps_by_status,
)

NOW = datetime(2026, 7, 1, 12, 0, tzinfo=UTC)


def test_capture_summary_and_low_battery(store: Store) -> None:
    make_species(store)
    trap = make_trap(store)
    for day, count, confidence in ((20, 2, "certain"), (21, 1, "possible")):
        record_capture(
            store,
            actor="ada",
            trap_slug=trap.slug,
            captured_at=datetime(2026, 6, day, 3, 15, tzinfo=UTC),
            species_slug="red-kite",
            individual_count=count,
            confidence=confidence,
            now=NOW,
        )
    record_capture(
        store,
        actor="ada",
        trap_slug=trap.slug,
        captured_at=datetime(2026, 6, 22, 3, 15, tzinfo=UTC),
        confidence="possible",
        now=NOW,
    )
    summary = capture_summary(store)
    assert len(summary) == 1
    assert summary[0].captures == 2 and summary[0].individuals == 3
    assert summary[0].certain_captures == 1
    assert low_battery_traps(store) == []
    record_battery(store, actor="ada", slug=trap.slug, battery_percent=20)
    low = low_battery_traps(store)
    assert [row.slug for row in low] == ["pond-cam-one"]
    assert low_battery_traps(store, threshold_percent=10) == []
    by_zone = captures_by_zone(store)
    assert [(row.zone_slug, row.traps, row.captures, row.individuals) for row in by_zone] == [
        ("north-pond", 1, 3, 4)
    ]
    assert [(row.status, row.traps) for row in traps_by_status(store)] == [("deployed", 1)]
    confidence = {
        row.confidence: (row.captures, row.identified) for row in captures_by_confidence(store)
    }
    assert confidence == {"certain": (1, 1), "possible": (2, 1)}
