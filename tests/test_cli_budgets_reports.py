import pytest

from helpers import json_rows, run_cli, run_cli_json


def test_budget_variance_forecast_commands(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    run_cli(
        db,
        "budget",
        "set",
        "--actor",
        "ada",
        "--year",
        "2026",
        "--category",
        "food",
        "--amount",
        "1200.00",
    )
    run_cli(
        db,
        "cost",
        "add",
        "--actor",
        "ada",
        "--category",
        "food",
        "--amount",
        "100.00",
        "--on",
        "2026-12-01",
    )
    capsys.readouterr()
    assert run_cli_json(db, "budget", "variance", "--year", "2026") == 0
    assert json_rows(capsys)[0]["variance_cents"] == 110000
    assert run_cli_json(db, "budget", "forecast", "--year", "2026", "--as-of", "2026-12-01") == 0
    assert json_rows(capsys)[0]["actual_cents"] == 10000
