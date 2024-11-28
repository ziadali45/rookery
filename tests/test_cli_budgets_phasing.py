import pytest

from helpers import json_rows, run_cli, run_cli_json


def test_budget_phasing_command(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    run_cli(
        db,
        "budget",
        "set",
        "--actor",
        "ada",
        "--year",
        "2027",
        "--category",
        "food",
        "--amount",
        "1000.01",
    )
    capsys.readouterr()
    assert run_cli_json(db, "budget", "phasing", "--year", "2027", "--category", "food") == 0
    rows = json_rows(capsys)
    assert len(rows) == 12
    assert sum(row["amount_cents"] for row in rows) == 100001
