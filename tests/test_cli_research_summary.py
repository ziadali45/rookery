"""Research summary commands."""

from __future__ import annotations

import pytest

from helpers import run_cli
from test_cli_research import add_project_cli


def test_summary_commands(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(db, "research", "project-summary") == 1
    capsys.readouterr()
    assert run_cli(db, "research", "publication-summary") == 1
    capsys.readouterr()
    assert add_project_cli(db) == 0
    capsys.readouterr()
    assert run_cli(db, "research", "project-summary") == 0
    assert "kite-diet-study" in capsys.readouterr().out
