import pytest

from helpers import add_species_cli, json_rows, run_cli, run_cli_json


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


def test_lab_range_commands(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert add_species_cli(db) == 0
    assert (
        run_cli(db, "lab", "type-add", "--actor", "ada", "--name", "Glucose", "--unit", "mmol/L")
        == 0
    )
    capsys.readouterr()
    assert (
        run_cli(
            db,
            "lab",
            "range-set",
            "--actor",
            "ada",
            "--test-type",
            "glucose",
            "--species",
            "red-kite",
            "--low-milli",
            "8000",
            "--high-milli",
            "16000",
        )
        == 0
    )
    assert "8000..16000" in capsys.readouterr().out
    assert run_cli_json(db, "lab", "range-list") == 0
    assert json_rows(capsys)[0]["species_slug"] == "red-kite"
