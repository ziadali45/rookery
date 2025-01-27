import pytest

from helpers import json_rows, run_cli_json, set_budget_cli


def test_budget_monthly_command(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    set_budget_cli(db)
    capsys.readouterr()
    assert run_cli_json(db, "budget", "monthly", "--year", "2026", "--category", "food") == 0
    rows = json_rows(capsys)
    assert len(rows) == 12
    assert rows[0]["phased_cents"] == 10000
