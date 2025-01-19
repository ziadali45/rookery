import pytest

from helpers import json_out, run_cli_json, set_budget_cli


def test_budget_total_command(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    set_budget_cli(db)
    capsys.readouterr()
    assert run_cli_json(db, "budget", "total", "--year", "2026") == 0
    row = json_out(capsys)
    assert row["budget_cents"] == 120000
    assert row["category_count"] == 1
