"""Ethics renewal command."""

from __future__ import annotations

import pytest

from helpers import run_cli
from test_cli_research import add_project_cli


def test_ethics_renew_command(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert add_project_cli(db) == 0
    capsys.readouterr()
    assert (
        run_cli(
            db,
            "research",
            "ethics-renew",
            "kite-diet-study",
            "--actor",
            "ada",
            "--approved-on",
            "2026-12-01",
            "--expires-on",
            "2028-01-01",
        )
        == 0
    )
    assert "ethics until 2028-01-01" in capsys.readouterr().out
