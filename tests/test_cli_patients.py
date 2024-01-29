import json

import pytest

from helpers import admit_patient_cli, run_cli, run_cli_json

HOUSED = ("--enclosure", "north-aviary", "--weight-g", "1100")


def test_patient_round_trip_text_and_json(
    patient_db: str, capsys: pytest.CaptureFixture[str]
) -> None:
    capsys.readouterr()
    assert admit_patient_cli(patient_db, extra=HOUSED) == 0
    assert "admitted patient kite-001" in capsys.readouterr().out
    assert run_cli(patient_db, "patient", "list") == 0
    assert "kite-001" in capsys.readouterr().out
    assert run_cli_json(patient_db, "patient", "show", "kite-001") == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "admitted"
    assert payload["species_slug"] == "red-kite"
    assert payload["enclosure_slug"] == "north-aviary"
    assert payload["weight_g"] == 1100


def test_empty_patient_list_exits_one(patient_db: str, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    assert run_cli(patient_db, "patient", "list") == 1
    assert "no patients yet" in capsys.readouterr().out


def test_missing_patient_exits_one(patient_db: str, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    assert run_cli(patient_db, "patient", "show", "ghost") == 1
    assert "not_found" in capsys.readouterr().err


def test_duplicate_patient_exits_one(patient_db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert admit_patient_cli(patient_db, extra=HOUSED) == 0
    capsys.readouterr()
    assert admit_patient_cli(patient_db, extra=HOUSED) == 1
    assert "conflict" in capsys.readouterr().err


def test_admit_unknown_species_exits_one(
    patient_db: str, capsys: pytest.CaptureFixture[str]
) -> None:
    capsys.readouterr()
    code = admit_patient_cli(patient_db, code="dodo-001", species="dodo", name="Dodo patient")
    assert code == 1
    assert "not_found" in capsys.readouterr().err


def test_transition_flow_and_refused_release(
    patient_db: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert admit_patient_cli(patient_db, extra=HOUSED) == 0
    capsys.readouterr()
    transition = ("patient", "transition", "kite-001", "--actor", "bo", "--to")
    assert run_cli(patient_db, *transition, "released") == 1
    assert "invalid_transition" in capsys.readouterr().err
    for status in ("stabilising", "in-care", "ready-for-release"):
        assert run_cli(patient_db, *transition, status) == 0
        assert f"now {status}" in capsys.readouterr().out
    # No signed-off assessment yet, so the release gate refuses.
    assert run_cli(patient_db, *transition, "released") == 1
    assert "signed-off" in capsys.readouterr().err
    assert run_cli(patient_db, "patient", "list", "--status", "ready-for-release") == 0
    assert "kite-001" in capsys.readouterr().out


def test_admitted_at_must_carry_offset(patient_db: str, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    code = admit_patient_cli(
        patient_db, code="kite-009", extra=("--admitted-at", "2026-12-28T08:00:00")
    )
    assert code == 2
    assert "invalid_input" in capsys.readouterr().err


def test_admit_with_cause(patient_db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert admit_patient_cli(patient_db, extra=("--cause", "orphaned")) == 0
    capsys.readouterr()
    assert run_cli(patient_db, "patient", "show", "kite-001") == 0
    assert "kite-001" in capsys.readouterr().out
    assert run_cli(patient_db, "report", "admissions", "--by", "cause") == 0
    assert "orphaned" in capsys.readouterr().out
