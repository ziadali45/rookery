import pytest

from helpers import json_rows, run_cli, run_cli_json


def test_budget_unbudgeted_command(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    run_cli(
        db,
        "cost",
        "add",
        "--actor",
        "ada",
        "--category",
        "food",
        "--amount",
        "25.00",
        "--on",
        "2026-03-01",
    )
    capsys.readouterr()
    assert run_cli_json(db, "budget", "unbudgeted", "--year", "2026") == 0
    rows = json_rows(capsys)
    assert rows[0]["category"] == "food"
    assert rows[0]["actual_cents"] == 2500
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
    assert run_cli(db, "budget", "unbudgeted", "--year", "2026") == 1
