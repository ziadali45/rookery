"""Doctor warns on awaiting files and errors."""

from __future__ import annotations

from datetime import date, datetime, timezone

UTC = timezone.utc
from pathlib import Path

from helpers_drops import make_channel
from rookery.doctor import inspect_database
from rookery.drop_errors import record_error
from rookery.drop_files import receive_file
from rookery.store import Store


def test_drop_findings(tmp_path: Path) -> None:
    path = tmp_path / "centre.db"
    store = Store(path)
    channel = make_channel(store)
    received = receive_file(
        store,
        actor="ada",
        channel_slug=channel.slug,
        filename="a.csv",
        byte_size=1,
        checksum="a1",
        received_on=date(2027, 1, 5),
    )
    record_error(
        store, actor="ada", file_id=received.id, row_number=1, code="bad", message="broken"
    )
    store.close()
    report = inspect_database(path, now=datetime(2027, 1, 6, 9, 0, tzinfo=UTC), within_days=30)
    statuses = {finding.check: finding.status for finding in report.findings}
    assert statuses["awaiting_drop_files"] == "warn"
    assert statuses["unresolved_drop_errors"] == "warn"
