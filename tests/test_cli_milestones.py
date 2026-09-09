"""Milestone commands."""

from __future__ import annotations

import pytest

from helpers import json_rows, run_cli, run_cli_json
from test_cli_research import add_project_cli


def test_milestone_commands(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert add_project_cli(db) == 0
    capsys.readouterr()
    assert run_cli(db, "research", "milestone-list") == 1
    capsys.readouterr()
    assert (
        run_cli(
            db,
            "research",
            "milestone-add",
            "--actor",
            "ada",
            "--project",
            "kite-diet-study",
            "--label",
            "Interim report",
            "--due-on",
            "2026-06-01",
        )
        == 0
    )
    assert "milestone 1 due 2026-06-01" in capsys.readouterr().out
    assert (
        run_cli(
            db,
            "research",
            "milestone-complete",
            "1",
            "--actor",
            "ada",
            "--on",
            "2026-05-30",
        )
        == 0
    )
    capsys.readouterr()
    assert run_cli_json(db, "research", "milestone-list", "--open-only") == 1
    capsys.readouterr()
    assert run_cli_json(db, "research", "milestone-list") == 0
    assert json_rows(capsys)[0]["completed_on"] == "2026-05-30"
