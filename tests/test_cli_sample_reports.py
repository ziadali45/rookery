"""Sample report commands."""

from __future__ import annotations

import pytest

from helpers import run_cli, run_cli_json


def test_sample_report_commands(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(db, "research", "sample-inventory") == 1
    capsys.readouterr()
    assert run_cli(db, "research", "sample-ageing", "--as-of", "2026-07-01") == 1
    assert "no ageing samples" in capsys.readouterr().out
    assert run_cli_json(db, "research", "sample-inventory") == 1
    capsys.readouterr()
    assert run_cli(db, "research", "sample-holders") == 1
