import json
from pathlib import Path

import pytest

from rookery.cli import main


@pytest.fixture()
def db(tmp_path: Path) -> str:
    return str(tmp_path / "centre.db")


def run(db: str, *args: str) -> int:
    return main(["--db", db, *args])


def test_init_reports_schema(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(db, "init") == 0
    assert "database ready" in capsys.readouterr().out


def test_species_round_trip_text_and_json(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run(db, "init") == 0
    capsys.readouterr()
    assert (
        run(
            db,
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
            "--protected",
        )
        == 0
    )
    assert "added species red-kite" in capsys.readouterr().out
    assert run(db, "species", "list") == 0
    assert "red-kite" in capsys.readouterr().out
    assert main(["--db", db, "--json", "species", "show", "red-kite"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["protected"] is True
    assert payload["diet_class"] == "carnivore"


def test_missing_species_exits_one(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    run(db, "init")
    capsys.readouterr()
    assert run(db, "species", "show", "dodo") == 1
    assert "not_found" in capsys.readouterr().err


def test_duplicate_species_exits_one(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    run(db, "init")
    add = [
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
    assert run(db, *add) == 0
    capsys.readouterr()
    assert run(db, *add) == 1
    assert "conflict" in capsys.readouterr().err


def test_archive_via_cli(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    run(db, "init")
    run(
        db,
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
    )
    capsys.readouterr()
    assert run(db, "species", "archive", "red-kite", "--actor", "ada") == 0
    assert "archived species red-kite" in capsys.readouterr().out
    assert run(db, "species", "list") == 0
    assert "no species yet" in capsys.readouterr().out
