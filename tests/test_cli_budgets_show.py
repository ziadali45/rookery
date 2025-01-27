import pytest

from helpers import json_out, run_cli, run_cli_json, set_budget_cli


def test_budget_show_command(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(db, "budget", "show", "--year", "2026", "--category", "food") == 1
    set_budget_cli(db)
    capsys.readouterr()
    assert run_cli_json(db, "budget", "show", "--year", "2026", "--category", "food") == 0
    row = json_out(capsys)
    assert (row["year"], row["category"], row["amount_cents"]) == (2026, "food", 120000)
