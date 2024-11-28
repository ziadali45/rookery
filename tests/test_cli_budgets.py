import pytest

from helpers import json_rows, run_cli, run_cli_json


def test_budget_set_list(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(db, "budget", "list", "--year", "2027") == 1
    capsys.readouterr()
    assert (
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
            "1200.00",
        )
        == 0
    )
    capsys.readouterr()
    assert run_cli_json(db, "budget", "list", "--year", "2027") == 0
    rows = json_rows(capsys)
    assert rows[0]["category"] == "food"
    assert rows[0]["amount_cents"] == 120000
