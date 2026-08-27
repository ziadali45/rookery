"""Doctor warns on overdue fleet and safety queues."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from helpers import make_coshh, make_equipment, make_risk, make_vehicle
from rookery.doctor import inspect_database
from rookery.store import Store


def test_fleet_safety_findings(tmp_path: Path) -> None:
    path = tmp_path / "centre.db"
    store = Store(path)
    make_vehicle(store)
    make_equipment(store)
    make_risk(store)
    make_coshh(store)
    store.close()
    moment = datetime(2027, 2, 1, 9, 0, tzinfo=timezone.utc)
    report = inspect_database(path, now=moment, within_days=30)
    statuses = {f.check: f.status for f in report.findings}
    assert statuses["overdue_vehicles"] == "warn"
    assert statuses["overdue_equipment"] == "warn"
    assert statuses["overdue_risk_reviews"] == "warn"
    assert statuses["overdue_coshh_reviews"] == "warn"
    assert statuses["overdue_equipment_loans"] == "ok"
