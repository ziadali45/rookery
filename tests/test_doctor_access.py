"""Doctor warns on overdue access requests."""

from __future__ import annotations

from datetime import date, datetime, timezone
from pathlib import Path

from helpers_access import make_profile
from rookery.access_requests import request_document
from rookery.doctor import inspect_database
from rookery.store import Store

UTC = timezone.utc


def test_access_finding(tmp_path: Path) -> None:
    path = tmp_path / "centre.db"
    store = Store(path)
    profile = make_profile(store)
    request_document(
        store,
        actor="ada",
        profile_slug=profile.slug,
        document="Annual report",
        requested_on=date(2027, 3, 1),
        due_on=date(2027, 3, 15),
    )
    store.close()
    report = inspect_database(path, now=datetime(2027, 3, 20, 9, 0, tzinfo=UTC), within_days=30)
    statuses = {finding.check: finding.status for finding in report.findings}
    assert statuses["overdue_access_requests"] == "warn"
