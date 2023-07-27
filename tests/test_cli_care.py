import json

import pytest

from helpers import add_person_cli, admit_patient_cli, run_cli, run_cli_json


@pytest.fixture()
def care_db(patient_db: str) -> str:
    assert add_person_cli(patient_db) == 0
    assert (
        admit_patient_cli(
            patient_db,
            extra=("--weight-g", "1000", "--admitted-at", "2026-12-20T09:00:00Z"),
        )
        == 0
    )
    return patient_db


def add_exam(db: str, *extra: str) -> int:
    return run_cli(
        db,
        "exam",
        "add",
        "--actor",
        "ada",
        "--patient",
        "kite-001",
        "--examiner",
        "vera-vet",
        "--examined-at",
        "2026-12-21T10:30:00Z",
        "--findings",
        "Wing droop, alert",
        "--prognosis",
        "fair",
        "--body-condition",
        "4",
        *extra,
    )


def create_plan(db: str, *extra: str) -> int:
    return run_cli(
        db,
        "care-plan",
        "create",
        "--actor",
        "ada",
        "--patient",
        "kite-001",
        "--created-by",
        "vera-vet",
        "--starts-on",
        "2026-12-21",
        "--ends-on",
        "2026-12-28",
        "--feeding",
        "Two mice daily",
        "--medication",
        "Meloxicam:500:24:oral",
        *extra,
    )


def test_exam_round_trip(care_db: str, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    assert add_exam(care_db, "--temperature-milli-c", "40500") == 0
    assert "recorded examination 1 for kite-001" in capsys.readouterr().out
    assert run_cli(care_db, "exam", "list", "kite-001") == 0
    assert "vera-vet" in capsys.readouterr().out
    assert run_cli_json(care_db, "exam", "list", "kite-001") == 0
    rows = json.loads(capsys.readouterr().out)["rows"]
    assert rows[0]["temperature_milli_c"] == 40500
    assert rows[0]["prognosis"] == "fair"


def test_empty_exam_and_plan_lists_exit_one(
    care_db: str, capsys: pytest.CaptureFixture[str]
) -> None:
    capsys.readouterr()
    assert run_cli(care_db, "exam", "list", "kite-001") == 1
    assert "no examinations yet" in capsys.readouterr().out
    assert run_cli(care_db, "care-plan", "list", "kite-001") == 1
    assert "no care plans yet" in capsys.readouterr().out


def test_exam_naive_timestamp_exits_two(care_db: str, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    code = run_cli(
        care_db,
        "exam",
        "add",
        "--actor",
        "ada",
        "--patient",
        "kite-001",
        "--examiner",
        "vera-vet",
        "--examined-at",
        "2026-12-21T10:30:00",
        "--findings",
        "Alert",
        "--prognosis",
        "fair",
        "--body-condition",
        "4",
    )
    assert code == 2
    assert "invalid_input" in capsys.readouterr().err


def test_care_plan_lifecycle_and_dose(care_db: str, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    assert create_plan(care_db) == 0
    assert "created care plan 1 for kite-001 (draft)" in capsys.readouterr().out
    assert run_cli(care_db, "care-plan", "activate", "1", "--actor", "ada") == 0
    assert "care plan 1 is now active" in capsys.readouterr().out
    assert run_cli_json(care_db, "care-plan", "show", "1") == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "active"
    assert payload["medications"][0]["name"] == "Meloxicam"
    assert run_cli_json(care_db, "care-plan", "dose", "1") == 0
    doses = json.loads(capsys.readouterr().out)["rows"]
    assert doses == [
        {
            "medication_name": "Meloxicam",
            "weight_g": 1000,
            "dose_milli_mg_per_kg": 500,
            "dose_milli_mg": 500,
            "frequency_hours": 24,
            "route": "oral",
        }
    ]
    assert run_cli(care_db, "care-plan", "complete", "1", "--actor", "ada") == 0
    capsys.readouterr()
    assert run_cli(care_db, "care-plan", "cancel", "1", "--actor", "ada") == 1
    assert "invalid_transition" in capsys.readouterr().err


def test_malformed_medication_exits_two(care_db: str, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    assert create_plan(care_db, "--medication", "Meloxicam-500") == 2
    assert "invalid_input" in capsys.readouterr().err
    assert create_plan(care_db, "--medication", "X:abc:24:oral") == 2
    capsys.readouterr()
    assert run_cli(care_db, "care-plan", "list", "kite-001") == 1
