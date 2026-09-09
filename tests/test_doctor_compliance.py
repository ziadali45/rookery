"""Doctor warns on expired permits, ethics, and overdue inspections."""

from __future__ import annotations

from datetime import date, datetime, timezone
from pathlib import Path

from helpers_permits import make_permit
from helpers_research import make_active_project
from rookery.doctor import inspect_database
from rookery.permit_inspections import record_inspection
from rookery.store import Store


def test_compliance_findings(tmp_path: Path) -> None:
    path = tmp_path / "centre.db"
    store = Store(path)
    permit = make_permit(store, issued_on=date(2025, 1, 1), expires_on=date(2026, 1, 1))
    record_inspection(
        store,
        actor="ada",
        permit_slug=permit.slug,
        inspected_on=date(2025, 6, 1),
        inspector="Rao",
        outcome="pass",
        next_due_on=date(2025, 12, 1),
    )
    make_active_project(store)
    store.close()
    moment = datetime(2027, 2, 1, 9, 0, tzinfo=timezone.utc)
    report = inspect_database(path, now=moment, within_days=30)
    statuses = {f.check: f.status for f in report.findings}
    assert statuses["expired_permits"] == "warn"
    assert statuses["expired_ethics"] == "warn"
    assert statuses["overdue_permit_inspections"] == "warn"
    assert statuses["expiring_permits"] == "ok"
