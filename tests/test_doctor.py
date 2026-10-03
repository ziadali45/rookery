"""Doctor structural checks against real database files."""

from __future__ import annotations

import os
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

from helpers import (
    foster_store,
    make_placement,
    make_stock_item,
    qualify_person,
    receive_stock,
    seed_active_care_plan,
)
from helpers_disease import disease_store, make_diagnosis, make_isolation
from helpers_education import education_store, make_visit
from rookery.care_tasks import generate_care_tasks
from rookery.doctor import inspect_database
from rookery.errors import InvalidInputError
from rookery.store import Store


def _checks(report_statuses: dict[str, str], name: str) -> str:
    return report_statuses[name]


def test_healthy_database(tmp_path: Path) -> None:
    path = tmp_path / "centre.db"
    Store(path).close()
    report = inspect_database(path)
    assert report.exit_status == 0
    statuses = {finding.check: finding.status for finding in report.findings}
    assert _checks(statuses, "integrity") == "ok"
    assert _checks(statuses, "schema") == "ok"
    assert report.to_dict()["healthy"] is True


def test_missing_database_is_unusable(tmp_path: Path) -> None:
    report = inspect_database(tmp_path / "nope.db")
    assert report.exit_status == 2
    assert not (tmp_path / "nope.db").exists()


@pytest.mark.skipif(sys.platform == "win32", reason="Windows lacks POSIX perms")
def test_loose_permissions_and_newer_schema(tmp_path: Path) -> None:
    path = tmp_path / "centre.db"
    Store(path).close()
    os.chmod(path, 0o644)
    report = inspect_database(path)
    assert report.exit_status == 1
    assert {f.check: f.status for f in report.findings}["permissions"] == "warn"
    store = Store(path)
    store.connection.execute("UPDATE schema_version SET version = 999")
    store.close()
    report = inspect_database(path)
    assert report.exit_status == 2
    assert {f.check: f.status for f in report.findings}["schema"] == "unusable"


def test_operational_findings(tmp_path: Path) -> None:
    path = tmp_path / "centre.db"
    store = Store(path)
    seed_active_care_plan(store)
    generate_care_tasks(
        store,
        actor="ada",
        patient_code="kite-001",
        from_date=date(2026, 12, 21),
        to_date=date(2026, 12, 21),
    )
    qualify_person(store, issued_on=date(2026, 1, 10), expires_on=date(2027, 1, 10))
    make_stock_item(store)
    receive_stock(store, expiry_on=date(2027, 1, 5))
    store.close()
    moment = datetime(2026, 12, 28, 9, 0, tzinfo=timezone.utc)
    report = inspect_database(path, now=moment, within_days=30)
    statuses = {finding.check: finding.status for finding in report.findings}
    assert statuses["overdue_tasks"] == "warn"
    assert statuses["expiring_qualifications"] == "warn"
    assert statuses["expiring_stock"] == "warn"
    assert report.exit_status == 1
    with pytest.raises(InvalidInputError):
        inspect_database(path, now=moment, within_days=0)


def test_corrupt_file_is_unusable(tmp_path: Path) -> None:
    path = tmp_path / "centre.db"
    path.write_bytes(b"this is not a sqlite database at all" * 10)
    os.chmod(path, 0o600)
    report = inspect_database(path)
    assert report.exit_status == 2


def test_intake_orphan_findings(tmp_path: Path) -> None:
    path = tmp_path / "centre.db"
    store = Store(path)
    store.connection.execute(
        "INSERT INTO intake_reports (code, found_location, found_at, condition,"
        " status, created_at, updated_at) VALUES"
        " ('intake-001', 'Path', '2026-12-20T08:00:00Z', 'injured',"
        "  'transporting', '2026-12-20T08:00:00Z', '2026-12-20T08:00:00Z')"
    )
    store.close()
    report = inspect_database(path)
    statuses = {finding.check: finding.status for finding in report.findings}
    assert statuses["transporting_without_transport"] == "fail"
    assert statuses["admitted_intake_without_patient"] == "ok"
    assert report.exit_status == 1


def test_stale_intake_warns(tmp_path: Path) -> None:
    path = tmp_path / "centre.db"
    store = Store(path)
    store.connection.execute(
        "INSERT INTO intake_reports (code, found_location, found_at, condition,"
        " status, created_at, updated_at) VALUES"
        " ('intake-001', 'Path', '2026-12-01T08:00:00Z', 'injured',"
        "  'new', '2026-12-01T08:00:00Z', '2026-12-01T08:00:00Z')"
    )
    store.close()
    moment = datetime(2026, 12, 20, 9, 0, tzinfo=timezone.utc)
    report = inspect_database(path, now=moment)
    statuses = {finding.check: finding.status for finding in report.findings}
    assert statuses["stale_intake"] == "warn"


def test_overdue_foster_checkin_warns(tmp_path: Path) -> None:
    path = tmp_path / "centre.db"
    store = foster_store(Store(path))
    make_placement(store)
    store.close()
    moment = datetime(2027, 1, 20, 9, 0, tzinfo=timezone.utc)
    report = inspect_database(path, now=moment)
    statuses = {finding.check: finding.status for finding in report.findings}
    assert statuses["overdue_foster_checkins"] == "warn"


def test_disease_findings_warn(tmp_path: Path) -> None:
    path = tmp_path / "centre.db"
    store = disease_store(Store(path))
    diagnosis = make_diagnosis(store, status="confirmed")
    make_isolation(store, diagnosis_id=diagnosis.id)
    store.close()
    moment = datetime(2027, 1, 20, 9, 0, tzinfo=timezone.utc)
    report = inspect_database(path, now=moment)
    statuses = {finding.check: finding.status for finding in report.findings}
    assert statuses["overdue_isolations"] == "warn"
    assert statuses["unisolated_confirmed"] == "ok"


def test_education_findings_warn(tmp_path: Path) -> None:
    path = tmp_path / "centre.db"
    store = education_store(Store(path))
    make_visit(store)
    store.close()
    moment = datetime(2027, 1, 10, 9, 0, tzinfo=timezone.utc)
    report = inspect_database(path, now=moment)
    statuses = {finding.check: finding.status for finding in report.findings}
    assert statuses["unconfirmed_visits"] == "warn"
