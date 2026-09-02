import pytest

from helpers import add_cost_cli, json_rows, run_cli, run_cli_json, set_budget_cli


def test_budget_unbudgeted_command(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    add_cost_cli(db, amount="25.00", on="2026-03-01")
    capsys.readouterr()
    assert run_cli_json(db, "budget", "unbudgeted", "--year", "2026") == 0
    rows = json_rows(capsys)
    assert rows[0]["category"] == "food"
    assert rows[0]["actual_cents"] == 2500
    set_budget_cli(db)
    capsys.readouterr()
    assert run_cli(db, "budget", "unbudgeted", "--year", "2026") == 1
