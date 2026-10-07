"""Doctor warns on overdue habitat queues."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from helpers_habitat import make_invasive_case, make_trap, make_zone
from rookery.camera_traps import record_battery
from rookery.doctor import inspect_database
from rookery.store import Store

UTC = timezone.utc


def test_habitat_findings(tmp_path: Path) -> None:
    path = tmp_path / "centre.db"
    store = Store(path)
    make_zone(store)
    make_invasive_case(store)
    trap = make_trap(store)
    record_battery(store, actor="ada", slug=trap.slug, battery_percent=10)
    store.close()
    moment = datetime(2026, 8, 1, 9, 0, tzinfo=UTC)
    report = inspect_database(path, now=moment, within_days=30)
    statuses = {finding.check: finding.status for finding in report.findings}
    assert statuses["overdue_invasive_follow_ups"] == "warn"
    assert statuses["low_battery_traps"] == "warn"
    assert statuses["untested_wet_zones"] == "warn"
