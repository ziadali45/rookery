"""Compliance calendar command."""

from __future__ import annotations

import pytest

from helpers import json_rows, run_cli, run_cli_json
from test_cli_permits import _add


def test_calendar_command(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(db, "compliance", "calendar", "--as-of", "2026-12-01") == 1
    capsys.readouterr()
    assert _add(db) == 0
    capsys.readouterr()
    assert run_cli_json(db, "compliance", "calendar", "--as-of", "2026-12-01") == 0
    rows = json_rows(capsys)
    assert rows[0]["kind"] == "permit-expiry" and rows[0]["days_remaining"] == 31
    assert run_cli(db, "compliance", "calendar", "--as-of", "2026-12-01", "--overdue-only") == 1
    capsys.readouterr()
    assert (
        run_cli_json(db, "compliance", "calendar", "--as-of", "2027-02-01", "--overdue-only") == 0
    )
    assert json_rows(capsys)[0]["overdue"] == 1
    assert run_cli(db, "compliance", "summary", "--as-of", "2026-12-01") == 0
    assert "1 deadline(s), 0 overdue" in capsys.readouterr().out
