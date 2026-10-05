"""Doctor stays quiet when habitat and partnership queues are clean."""

from __future__ import annotations

from datetime import datetime, timezone

UTC = timezone.utc
from pathlib import Path

from helpers_habitat import make_water_test
from helpers_partnerships import make_mou, make_protocol
from rookery.doctor import inspect_database
from rookery.store import Store


def test_clean_queues_report_ok(tmp_path: Path) -> None:
    path = tmp_path / "centre.db"
    store = Store(path)
    make_water_test(store)
    make_mou(store)
    make_protocol(store)
    store.close()
    moment = datetime(2026, 6, 15, 9, 0, tzinfo=UTC)
    report = inspect_database(path, now=moment, within_days=30)
    statuses = {finding.check: finding.status for finding in report.findings}
    for check in (
        "overdue_invasive_follow_ups",
        "low_battery_traps",
        "untested_wet_zones",
        "expired_mous",
        "stale_referrals",
        "overdue_protocol_reviews",
    ):
        assert statuses[check] == "ok", check
