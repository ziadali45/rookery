"""Permit report commands."""

from __future__ import annotations

import pytest

from helpers import add_species_cli, json_rows, run_cli, run_cli_json
from test_cli_permits import _add


def test_expiry_and_portfolio(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert _add(db) == 0
    capsys.readouterr()
    assert run_cli_json(db, "permit", "expiring", "--as-of", "2026-12-01") == 0
    assert json_rows(capsys)[0]["days_to_expiry"] == 31
    assert run_cli(db, "permit", "expired", "--as-of", "2026-12-01") == 1
    capsys.readouterr()
    assert run_cli_json(db, "permit", "portfolio", "--as-of", "2026-12-01") == 0
    assert json_rows(capsys)[0]["valid"] == 1
    assert run_cli(db, "permit", "overdue-inspections", "--as-of", "2026-12-01") == 1


def test_by_authority(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert _add(db) == 0
    capsys.readouterr()
    assert run_cli_json(db, "permit", "by-authority", "--as-of", "2026-06-01") == 0
    assert json_rows(capsys)[0]["authority"] == "Wildlife Agency"


def test_reminders_and_unmet(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert _add(db) == 0
    capsys.readouterr()
    assert run_cli_json(db, "permit", "renewal-reminders", "--as-of", "2026-12-01") == 0
    assert json_rows(capsys)[0]["slug"] == "keeping-permit-2026"
    assert run_cli(db, "permit", "unmet-conditions") == 1


def test_gaps_empty_without_patients(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert add_species_cli(db) == 0
    capsys.readouterr()
    assert run_cli(db, "permit", "gaps", "--as-of", "2026-06-01") == 1
    assert "no coverage gaps" in capsys.readouterr().out
