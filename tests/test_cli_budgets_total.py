import pytest

from helpers import json_out, run_cli, run_cli_json


def test_budget_total_command(db: str, capsys: pytest.CaptureFixture[str]) -> None:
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
    assert run_cli_json(db, "budget", "total", "--year", "2026") == 0
    row = json_out(capsys)
    assert row["budget_cents"] == 120000
    assert row["category_count"] == 1
