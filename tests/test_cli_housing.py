import json

import pytest

from helpers import admit_patient_cli, run_cli, run_cli_json


def test_house_move_unhouse_flow(patient_db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert admit_patient_cli(patient_db) == 0
    capsys.readouterr()
    house = ("patient", "house", "kite-001", "--actor", "ada", "--enclosure")
    assert run_cli(patient_db, *house, "north-aviary") == 0
    assert "housed in north-aviary" in capsys.readouterr().out
    assert run_cli(patient_db, *house, "north-aviary") == 1
    assert "conflict" in capsys.readouterr().err
    assert run_cli(patient_db, "patient", "unhouse", "kite-001", "--actor", "bo") == 0
    assert "no longer housed" in capsys.readouterr().out
    assert run_cli(patient_db, "patient", "unhouse", "kite-001", "--actor", "bo") == 1
    capsys.readouterr()
    move = ("patient", "move", "kite-001", "--actor", "bo", "--enclosure")
    assert run_cli(patient_db, *move, "north-aviary") == 1
    assert "conflict" in capsys.readouterr().err


def test_house_capacity_conflict_exits_one(
    patient_db: str, capsys: pytest.CaptureFixture[str]
) -> None:
    housed = ("--enclosure", "north-aviary")
    assert admit_patient_cli(patient_db, extra=housed) == 0
    capsys.readouterr()
    assert admit_patient_cli(patient_db, code="kite-002", extra=housed) == 1
    assert "conflict" in capsys.readouterr().err


def test_quarantine_flag_and_command(patient_db: str, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    assert admit_patient_cli(patient_db, extra=("--quarantine",)) == 0
    capsys.readouterr()
    assert run_cli_json(patient_db, "patient", "show", "kite-001") == 0
    assert json.loads(capsys.readouterr().out)["quarantined"] is True
    house = ("patient", "house", "kite-001", "--actor", "ada", "--enclosure", "north-aviary")
    assert run_cli(patient_db, *house) == 1
    assert "conflict" in capsys.readouterr().err
    off = ("patient", "quarantine", "kite-001", "--actor", "bo", "--off")
    assert run_cli(patient_db, *off) == 0
    assert "quarantine off" in capsys.readouterr().out
    assert run_cli(patient_db, *house) == 0
    capsys.readouterr()
    on = ("patient", "quarantine", "kite-001", "--actor", "bo", "--on")
    assert run_cli(patient_db, *on) == 1
    assert "conflict" in capsys.readouterr().err


def test_occupancy_text_json_and_missing(
    patient_db: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert admit_patient_cli(patient_db, extra=("--enclosure", "north-aviary")) == 0
    capsys.readouterr()
    assert run_cli(patient_db, "enclosure", "occupancy") == 0
    out = capsys.readouterr().out
    assert "north-aviary" in out
    assert run_cli_json(patient_db, "enclosure", "occupancy", "north-aviary") == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["occupied_units"] == 8
    assert payload["free_units"] == 0
    assert payload["patient_codes"] == ["kite-001"]
    assert run_cli(patient_db, "enclosure", "occupancy", "ghost") == 1
    assert "not_found" in capsys.readouterr().err


def test_occupancy_empty_database_exits_one(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    assert run_cli(db, "enclosure", "occupancy") == 1
    assert "no enclosures yet" in capsys.readouterr().out
