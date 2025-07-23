"""Condition check commands."""

from __future__ import annotations

import pytest

from helpers import json_rows, run_cli, run_cli_json
from test_cli_permits import _add


def test_condition_check_commands(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert _add(db) == 0
    capsys.readouterr()
    assert run_cli(db, "permit", "condition-checks") == 1
    capsys.readouterr()
    assert (
        run_cli(
            db,
            "permit",
            "condition-check",
            "keeping-permit-2026",
            "--actor",
            "ada",
            "--label",
            "Monthly vet review",
            "--checked-on",
            "2026-06-01",
            "--checked-by",
            "ada",
            "--result",
            "met",
        )
        == 0
    )
    assert "condition met" in capsys.readouterr().out
    assert run_cli_json(db, "permit", "condition-checks", "--result", "met") == 0
    assert json_rows(capsys)[0]["condition_label"] == "Monthly vet review"
