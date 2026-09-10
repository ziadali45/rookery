"""Doctor structural checks against real database files."""

from __future__ import annotations

import os
from pathlib import Path

from rookery.doctor import inspect_database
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


def test_corrupt_file_is_unusable(tmp_path: Path) -> None:
    path = tmp_path / "centre.db"
    path.write_bytes(b"this is not a sqlite database at all" * 10)
    os.chmod(path, 0o600)
    report = inspect_database(path)
    assert report.exit_status == 2
