import json
from pathlib import Path

import pytest

from rookery.cli import main


@pytest.fixture()
def db(tmp_path: Path) -> str:
    path = str(tmp_path / "centre.db")
    assert main(["--db", path, "init"]) == 0
    return path


def run(db: str, *args: str) -> int:
    return main(["--db", db, *args])


def add_aviary(db: str) -> int:
    return run(
        db,
        "enclosure",
        "add",
        "--actor",
        "ada",
        "--name",
        "North Aviary",
        "--habitat",
        "aviary",
        "--capacity-units",
        "8",
        "--location",
        "Block A",
    )


def test_enclosure_round_trip_text_and_json(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    assert add_aviary(db) == 0
    assert "added enclosure north-aviary" in capsys.readouterr().out
    assert run(db, "enclosure", "list") == 0
    assert "north-aviary" in capsys.readouterr().out
    assert main(["--db", db, "--json", "enclosure", "show", "north-aviary"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["capacity_units"] == 8
    assert payload["status"] == "available"
    assert payload["location"] == "Block A"


def test_empty_enclosure_list_exits_one(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    assert run(db, "enclosure", "list") == 1
    assert "no enclosures yet" in capsys.readouterr().out


def test_missing_enclosure_exits_one(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    assert run(db, "enclosure", "show", "ghost") == 1
    assert "not_found" in capsys.readouterr().err


def test_duplicate_enclosure_exits_one(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert add_aviary(db) == 0
    capsys.readouterr()
    assert add_aviary(db) == 1
    assert "conflict" in capsys.readouterr().err


def test_enclosure_status_flow_and_refused_transition(
    db: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert add_aviary(db) == 0
    capsys.readouterr()
    assert run(db, "enclosure", "status", "north-aviary", "--actor", "bo", "--to", "closed") == 0
    assert "now closed" in capsys.readouterr().out
    assert (
        run(
            db,
            "enclosure",
            "status",
            "north-aviary",
            "--actor",
            "bo",
            "--to",
            "available",
        )
        == 1
    )
    assert "invalid_transition" in capsys.readouterr().err


def test_enclosure_list_filters(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert add_aviary(db) == 0
    capsys.readouterr()
    assert run(db, "enclosure", "list", "--habitat", "pond") == 1
    capsys.readouterr()
    assert run(db, "enclosure", "list", "--status", "available") == 0
    assert "north-aviary" in capsys.readouterr().out
