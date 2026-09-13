import json
from pathlib import Path

import pytest

from rookery.cli import main


@pytest.fixture()
def db(tmp_path: Path) -> str:
    path = str(tmp_path / "centre.db")
    assert main(["--db", path, "init"]) == 0
    assert (
        main(
            [
                "--db",
                path,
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
    assert (
        main(
            [
                "--db",
                path,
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
            ]
        )
        == 0
    )
    return path


def run(db: str, *args: str) -> int:
    return main(["--db", db, *args])


def admit(db: str, code: str = "kite-001") -> int:
    return run(
        db,
        "patient",
        "admit",
        "--actor",
        "ada",
        "--code",
        code,
        "--species",
        "red-kite",
        "--name",
        "Kite patient",
        "--enclosure",
        "north-aviary",
        "--weight-g",
        "1100",
    )


def test_patient_round_trip_text_and_json(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    assert admit(db) == 0
    assert "admitted patient kite-001" in capsys.readouterr().out
    assert run(db, "patient", "list") == 0
    assert "kite-001" in capsys.readouterr().out
    assert main(["--db", db, "--json", "patient", "show", "kite-001"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "admitted"
    assert payload["species_slug"] == "red-kite"
    assert payload["enclosure_slug"] == "north-aviary"
    assert payload["weight_g"] == 1100


def test_empty_patient_list_exits_one(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    assert run(db, "patient", "list") == 1
    assert "no patients yet" in capsys.readouterr().out


def test_missing_patient_exits_one(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    assert run(db, "patient", "show", "ghost") == 1
    assert "not_found" in capsys.readouterr().err


def test_duplicate_patient_exits_one(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert admit(db) == 0
    capsys.readouterr()
    assert admit(db) == 1
    assert "conflict" in capsys.readouterr().err


def test_admit_unknown_species_exits_one(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    code = run(
        db,
        "patient",
        "admit",
        "--actor",
        "ada",
        "--code",
        "dodo-001",
        "--species",
        "dodo",
        "--name",
        "Dodo patient",
    )
    assert code == 1
    assert "not_found" in capsys.readouterr().err


def test_transition_flow_and_refused_release(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert admit(db) == 0
    capsys.readouterr()
    assert run(db, "patient", "transition", "kite-001", "--actor", "bo", "--to", "released") == 1
    assert "invalid_transition" in capsys.readouterr().err
    for status in ("stabilising", "in-care", "ready-for-release", "released"):
        assert run(db, "patient", "transition", "kite-001", "--actor", "bo", "--to", status) == 0
        assert f"now {status}" in capsys.readouterr().out
    assert run(db, "patient", "list", "--status", "released") == 0
    assert "kite-001" in capsys.readouterr().out


def test_admitted_at_must_carry_offset(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    code = run(
        db,
        "patient",
        "admit",
        "--actor",
        "ada",
        "--code",
        "kite-009",
        "--species",
        "red-kite",
        "--name",
        "Kite patient",
        "--admitted-at",
        "2026-12-28T08:00:00",
    )
    assert code == 2
    assert "invalid_input" in capsys.readouterr().err
