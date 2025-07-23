"""Permit inspection commands."""

from __future__ import annotations

import pytest

from helpers import json_rows, run_cli, run_cli_json
from test_cli_permits import _add


def test_inspect_and_list(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert _add(db) == 0
    capsys.readouterr()
    assert run_cli(db, "permit", "inspections") == 1
    capsys.readouterr()
    assert (
        run_cli(
            db,
            "permit",
            "inspect",
            "keeping-permit-2026",
            "--actor",
            "ada",
            "--inspected-on",
            "2026-06-01",
            "--inspector",
            "Rao",
            "--outcome",
            "pass",
            "--next-due-on",
            "2027-06-01",
        )
        == 0
    )
    assert "inspection pass" in capsys.readouterr().out
    assert run_cli_json(db, "permit", "inspections", "--outcome", "pass") == 0
    assert json_rows(capsys)[0]["inspector"] == "Rao"
