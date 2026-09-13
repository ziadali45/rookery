import json

import pytest

from helpers import (
    add_person_cli,
    admit_patient_cli,
    create_care_plan_cli,
    run_cli,
    run_cli_json,
)


@pytest.fixture()
def plan_db(patient_db: str) -> str:
    assert add_person_cli(patient_db) == 0
    assert admit_patient_cli(patient_db, extra=("--weight-g", "1000")) == 0
    assert create_care_plan_cli(patient_db) == 0
    assert run_cli(patient_db, "care-plan", "activate", "1", "--actor", "ada") == 0
    return patient_db


def generate(db: str) -> int:
    return run_cli(
        db,
        "round",
        "generate",
        "--actor",
        "ada",
        "--patient",
        "kite-001",
        "--from-date",
        "2026-12-21",
        "--to-date",
        "2026-12-22",
    )


def test_round_generate_list_and_idempotent(
    plan_db: str, capsys: pytest.CaptureFixture[str]
) -> None:
    capsys.readouterr()
    assert generate(plan_db) == 0
    assert "generated 4 care tasks" in capsys.readouterr().out
    assert generate(plan_db) == 0
    assert "generated 0 care tasks" in capsys.readouterr().out
    assert run_cli_json(plan_db, "round", "list", "--patient", "kite-001") == 0
    assert len(json.loads(capsys.readouterr().out)["rows"]) == 4


def test_round_overdue_is_negative_answer(plan_db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert generate(plan_db) == 0
    capsys.readouterr()
    assert run_cli(plan_db, "round", "overdue", "--now", "2026-12-21T07:00:00+00:00") == 0
    assert "no overdue tasks" in capsys.readouterr().out
    assert run_cli(plan_db, "round", "overdue", "--now", "2026-12-23T09:00:00+00:00") == 1
    assert "Meloxicam" in capsys.readouterr().out


def test_round_list_empty_exits_one(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    assert run_cli(db, "round", "list") == 1
    assert "no care tasks yet" in capsys.readouterr().out


def test_round_complete_and_skip(plan_db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert generate(plan_db) == 0
    capsys.readouterr()
    complete = ("round", "complete", "3", "--actor", "ada", "--by", "vera-vet")
    assert run_cli(plan_db, *complete) == 0
    assert "completed task 3 dose 500 milli-mg" in capsys.readouterr().out
    assert run_cli(plan_db, *complete) == 1
    assert "invalid_transition" in capsys.readouterr().err
    skip = ("round", "skip", "1", "--actor", "ada", "--reason", "Refused food")
    assert run_cli_json(plan_db, *skip) == 0
    assert json.loads(capsys.readouterr().out)["skip_reason"] == "Refused food"
