import json
from pathlib import Path

import pytest

from helpers import add_species_cli, run_cli, run_cli_json
from rookery.cli import main


def test_init_reports_schema(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(db, "init") == 0
    assert "database ready" in capsys.readouterr().out


def test_species_round_trip_text_and_json(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    assert add_species_cli(db, extra=("--protected",)) == 0
    assert "added species red-kite" in capsys.readouterr().out
    assert run_cli(db, "species", "list") == 0
    assert "red-kite" in capsys.readouterr().out
    assert run_cli_json(db, "species", "show", "red-kite") == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["protected"] is True
    assert payload["diet_class"] == "carnivore"


def test_missing_species_exits_one(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    assert run_cli(db, "species", "show", "dodo") == 1
    assert "not_found" in capsys.readouterr().err


def test_duplicate_species_exits_one(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert add_species_cli(db) == 0
    capsys.readouterr()
    assert add_species_cli(db) == 1
    assert "conflict" in capsys.readouterr().err


def test_archive_via_cli(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert add_species_cli(db) == 0
    capsys.readouterr()
    assert run_cli(db, "species", "archive", "red-kite", "--actor", "ada") == 0
    assert "archived species red-kite" in capsys.readouterr().out
    assert run_cli(db, "species", "list") == 1
    assert "no species yet" in capsys.readouterr().out


def test_empty_species_list_exits_one(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    assert run_cli(db, "species", "list") == 1
    assert "no species yet" in capsys.readouterr().out


def test_environment_database_and_json_mutation_log(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("ROOKERY_DB", str(tmp_path / "env.db"))
    monkeypatch.setenv("ROOKERY_LOG_LEVEL", "INFO")
    monkeypatch.setenv("ROOKERY_LOG_FORMAT", "json")
    assert main(["init"]) == 0
    capsys.readouterr()
    assert (
        main(
            [
                "species",
                "add",
                "--actor",
                "ada",
                "--name",
                "Red kite",
                "--diet-class",
                "carnivore",
                "--habitat",
                "aviary",
                "--size-class",
                "large",
            ]
        )
        == 0
    )
    captured = capsys.readouterr()
    assert "added species red-kite" in captured.out
    records = [json.loads(line) for line in captured.err.strip().splitlines()]
    payload = next(record for record in records if record["logger"] == "rookery.audit")
    assert payload["actor"] == "ada"
    assert payload["entity"] == "species"
    assert records[-1]["logger"] == "rookery.metrics"


def test_invalid_environment_log_level_exits_two(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("ROOKERY_LOG_LEVEL", "chatty")
    assert main(["--json", "init"]) == 2
    assert "invalid_input" in capsys.readouterr().err
