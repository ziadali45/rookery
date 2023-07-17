import json

import pytest

from helpers import add_enclosure_cli, run_cli, run_cli_json


def add_aviary(db: str) -> int:
    return add_enclosure_cli(db, extra=("--location", "Block A"))


def test_enclosure_round_trip_text_and_json(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    assert add_aviary(db) == 0
    assert "added enclosure north-aviary" in capsys.readouterr().out
    assert run_cli(db, "enclosure", "list") == 0
    assert "north-aviary" in capsys.readouterr().out
    assert run_cli_json(db, "enclosure", "show", "north-aviary") == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["capacity_units"] == 8
    assert payload["status"] == "available"
    assert payload["location"] == "Block A"


def test_empty_enclosure_list_exits_one(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    assert run_cli(db, "enclosure", "list") == 1
    assert "no enclosures yet" in capsys.readouterr().out


def test_missing_enclosure_exits_one(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    assert run_cli(db, "enclosure", "show", "ghost") == 1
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
    status = ("enclosure", "status", "north-aviary", "--actor", "bo", "--to")
    assert run_cli(db, *status, "closed") == 0
    assert "now closed" in capsys.readouterr().out
    assert run_cli(db, *status, "available") == 1
    assert "invalid_transition" in capsys.readouterr().err


def test_enclosure_list_filters(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert add_aviary(db) == 0
    capsys.readouterr()
    assert run_cli(db, "enclosure", "list", "--habitat", "pond") == 1
    capsys.readouterr()
    assert run_cli(db, "enclosure", "list", "--status", "available") == 0
    assert "north-aviary" in capsys.readouterr().out
