import json

import pytest

from helpers import add_person_cli, admit_patient_cli, run_cli, run_cli_json


def qualify_cli(db: str, *, expires_on: str = "2027-02-01") -> int:
    return run_cli(
        db,
        "people",
        "qualify",
        "vera-vet",
        "--actor",
        "ada",
        "--kind",
        "anaesthesia",
        "--issued-on",
        "2026-02-01",
        "--expires-on",
        expires_on,
    )


def test_people_round_trip_text_and_json(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    assert add_person_cli(db) == 0
    assert "added person vera-vet" in capsys.readouterr().out
    assert run_cli(db, "people", "list") == 0
    assert "vera-vet" in capsys.readouterr().out
    assert run_cli_json(db, "people", "show", "vera-vet") == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["role"] == "vet"
    assert payload["status"] == "active"


def test_empty_people_list_exits_one(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    assert run_cli(db, "people", "list") == 1
    assert "no people yet" in capsys.readouterr().out


def test_people_status_and_qualifications(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert add_person_cli(db) == 0
    capsys.readouterr()
    assert qualify_cli(db) == 0
    assert "qualified in anaesthesia" in capsys.readouterr().out
    assert run_cli(db, "people", "qualifications", "vera-vet", "--on", "2026-06-01") == 0
    out = capsys.readouterr().out
    assert "anaesthesia" in out
    assert "yes" in out
    assert run_cli(db, "people", "qualifications", "vera-vet", "--on", "2027-03-01") == 0
    assert "no" in capsys.readouterr().out
    assert run_cli(db, "people", "status", "vera-vet", "--actor", "ada", "--to", "left") == 0
    assert "now left" in capsys.readouterr().out
    assert qualify_cli(db, expires_on="2028-02-01") == 1
    assert "conflict" in capsys.readouterr().err


def test_people_invalid_input_exits_two(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    assert add_person_cli(db, email="not-an-email") == 2
    assert "invalid_input" in capsys.readouterr().err
    assert add_person_cli(db, joined_on="05/01/2026") == 2
    assert "invalid_input" in capsys.readouterr().err


def test_weigh_and_weights_flow(patient_db: str, capsys: pytest.CaptureFixture[str]) -> None:
    admitted = ("--weight-g", "1000", "--admitted-at", "2026-12-20T09:00:00+00:00")
    assert admit_patient_cli(patient_db, extra=admitted) == 0
    capsys.readouterr()
    assert (
        run_cli(
            patient_db,
            "patient",
            "weigh",
            "kite-001",
            "--actor",
            "ada",
            "--weight-g",
            "1250",
            "--recorded-at",
            "2026-12-21T10:00:00+00:00",
        )
        == 0
    )
    assert "weighed 1250g" in capsys.readouterr().out
    assert run_cli_json(patient_db, "patient", "weights", "kite-001") == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["summary"]["current_weight_g"] == 1250
    assert payload["summary"]["change_from_admission_g"] == 250
    assert payload["summary"]["release_weight_status"] == "unknown"
    assert len(payload["records"]) == 1
    assert run_cli(patient_db, "patient", "weights", "kite-001") == 0
    assert "current weight 1250g" in capsys.readouterr().out


def test_weigh_naive_timestamp_exits_two(
    patient_db: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert admit_patient_cli(patient_db) == 0
    capsys.readouterr()
    assert (
        run_cli(
            patient_db,
            "patient",
            "weigh",
            "kite-001",
            "--actor",
            "ada",
            "--weight-g",
            "900",
            "--recorded-at",
            "2026-12-28T10:00:00",
        )
        == 2
    )
    assert "invalid_input" in capsys.readouterr().err


def test_weights_missing_patient_exits_one(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    assert run_cli(db, "patient", "weights", "ghost") == 1
    assert "not_found" in capsys.readouterr().err
