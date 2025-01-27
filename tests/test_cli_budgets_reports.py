import pytest

from helpers import add_cost_cli, json_rows, run_cli_json, set_budget_cli


def test_budget_variance_forecast_commands(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    set_budget_cli(db)
    add_cost_cli(db)
    capsys.readouterr()
    assert run_cli_json(db, "budget", "variance", "--year", "2026") == 0
    assert json_rows(capsys)[0]["variance_cents"] == 110000
    assert run_cli_json(db, "budget", "forecast", "--year", "2026", "--as-of", "2026-12-01") == 0
    assert json_rows(capsys)[0]["actual_cents"] == 10000
