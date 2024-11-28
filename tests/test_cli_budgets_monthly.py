import pytest

from helpers import json_rows, run_cli, run_cli_json


def test_budget_monthly_command(db: str, capsys: pytest.CaptureFixture[str]) -> None:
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
    capsys.readouterr()
    assert run_cli_json(db, "budget", "monthly", "--year", "2026", "--category", "food") == 0
    rows = json_rows(capsys)
    assert len(rows) == 12
    assert rows[0]["phased_cents"] == 10000
