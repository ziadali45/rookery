"""Doctor warns on stale partnership queues."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from helpers_partnerships import make_mou, make_protocol, make_referral
from rookery.doctor import inspect_database
from rookery.store import Store

UTC = timezone.utc


def test_partnership_findings(tmp_path: Path) -> None:
    path = tmp_path / "centre.db"
    store = Store(path)
    make_mou(store)
    make_referral(store)
    make_protocol(store)
    store.close()
    moment = datetime(2027, 3, 1, 9, 0, tzinfo=UTC)
    report = inspect_database(path, now=moment, within_days=30)
    statuses = {finding.check: finding.status for finding in report.findings}
    assert statuses["expired_mous"] == "warn"
    assert statuses["stale_referrals"] == "warn"
    assert statuses["overdue_protocol_reviews"] == "warn"
