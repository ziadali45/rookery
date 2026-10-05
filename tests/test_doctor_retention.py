"""Doctor warns on holds and stale runs."""

from __future__ import annotations

from datetime import date, datetime, timezone

UTC = timezone.utc
from pathlib import Path

from helpers_retention import make_policy
from rookery.archival_runs import plan_run
from rookery.doctor import inspect_database
from rookery.retention_holds import place_hold
from rookery.store import Store


def test_retention_findings(tmp_path: Path) -> None:
    path = tmp_path / "centre.db"
    store = Store(path)
    policy = make_policy(store)
    plan_run(store, actor="ada", policy_slug=policy.slug, run_on=date(2027, 1, 1), items_planned=3)
    place_hold(
        store, actor="ada", policy_slug=policy.slug, reason="audit", placed_on=date(2027, 1, 5)
    )
    store.close()
    report = inspect_database(path, now=datetime(2027, 3, 1, 9, 0, tzinfo=UTC), within_days=30)
    statuses = {finding.check: finding.status for finding in report.findings}
    assert statuses["active_retention_holds"] == "warn"
    assert statuses["stale_archival_runs"] == "warn"
