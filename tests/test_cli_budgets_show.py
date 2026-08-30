import pytest

from helpers import json_out, run_cli, run_cli_json


def test_budget_show_command(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(db, "budget", "show", "--year", "2026", "--category", "food") == 1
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
    assert run_cli_json(db, "budget", "show", "--year", "2026", "--category", "food") == 0
    row = json_out(capsys)
    assert (row["year"], row["category"], row["amount_cents"]) == (2026, "food", 120000)
