import pytest

from helpers import json_rows, run_cli, run_cli_json


def test_lab_type_commands(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(db, "lab", "type-list") == 1
    capsys.readouterr()
    assert (
        run_cli(db, "lab", "type-add", "--actor", "ada", "--name", "Glucose", "--unit", "mmol/L")
        == 0
    )
    assert "glucose" in capsys.readouterr().out
    assert run_cli_json(db, "lab", "type-list") == 0
    assert [row["slug"] for row in json_rows(capsys)] == ["glucose"]
