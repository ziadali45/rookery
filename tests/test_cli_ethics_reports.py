"""Ethics report commands."""

from __future__ import annotations

import pytest

from helpers import json_rows, run_cli, run_cli_json
from test_cli_research_samples import activate_cli


def test_ethics_report_commands(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    activate_cli(db)
    capsys.readouterr()
    assert run_cli_json(db, "research", "ethics-expiring", "--as-of", "2026-12-01") == 0
    assert json_rows(capsys)[0]["slug"] == "kite-diet-study"
    assert run_cli(db, "research", "ethics-expired", "--as-of", "2026-12-01") == 1
    capsys.readouterr()
    assert run_cli_json(db, "research", "ethics-expired", "--as-of", "2027-02-01") == 0
    assert json_rows(capsys)[0]["ethics_validity"] == "expired"
