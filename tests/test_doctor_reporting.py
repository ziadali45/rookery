"""Doctor warns on overdue packs and unverified figures."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from helpers_reporting import make_pack
from rookery.doctor import inspect_database
from rookery.report_figures import record_figure
from rookery.store import Store

UTC = timezone.utc


def test_reporting_findings(tmp_path: Path) -> None:
    path = tmp_path / "centre.db"
    store = Store(path)
    pack = make_pack(store)
    record_figure(
        store,
        actor="ada",
        pack_slug=pack.slug,
        label="released",
        value=1,
        unit="count",
        source="register",
    )
    store.close()
    report = inspect_database(path, now=datetime(2027, 4, 1, 9, 0, tzinfo=UTC), within_days=30)
    statuses = {finding.check: finding.status for finding in report.findings}
    assert statuses["overdue_report_packs"] == "warn"
    assert statuses["unverified_report_figures"] == "warn"
