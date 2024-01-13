import pytest

from helpers import json_out, json_rows, run_cli, run_cli_json

REPORT = (
    "intake",
    "report",
    "intake-001",
    "--actor",
    "ada",
    "--found-location",
    "Riverside path",
    "--found-at",
    "2026-12-20T09:30:00+00:00",
    "--condition",
    "injured",
    "--bleeding",
)


def test_intake_report_queue_and_triage_cli(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli_json(db, *REPORT) == 0
    created = json_out(capsys)
    assert created["priority_score"] == 65
    assert run_cli_json(db, "intake", "queue") == 0
    assert [row["code"] for row in json_rows(capsys)] == ["intake-001"]
    assert run_cli(db, "intake", "triage", "intake-001", "--actor", "ada") == 0
    capsys.readouterr()
    assert run_cli_json(db, "intake", "show", "intake-001") == 0
    assert json_out(capsys)["status"] == "triaged"
    assert run_cli(db, "intake", "list", "--status", "closed") == 1


def test_intake_duplicates_close_and_admit_cli(
    patient_db: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run_cli(patient_db, *REPORT, "--species-guess", "kite") == 0
    assert (
        run_cli(
            patient_db,
            "intake",
            "report",
            "intake-002",
            "--actor",
            "ada",
            "--found-location",
            "Riverside path",
            "--found-at",
            "2026-12-20T10:00:00+00:00",
            "--condition",
            "injured",
            "--species-guess",
            "kite",
        )
        == 0
    )
    capsys.readouterr()
    assert run_cli_json(patient_db, "intake", "duplicates", "intake-001") == 0
    assert [row["code"] for row in json_rows(capsys)] == ["intake-002"]
    assert (
        run_cli(
            patient_db,
            "intake",
            "duplicate",
            "intake-002",
            "--of",
            "intake-001",
            "--actor",
            "ada",
        )
        == 0
    )
    capsys.readouterr()
    assert (
        run_cli_json(
            patient_db,
            "intake",
            "admit",
            "intake-001",
            "--actor",
            "ada",
            "--patient-code",
            "kite-001",
            "--patient-name",
            "Kite",
            "--species",
            "red-kite",
        )
        == 0
    )
    assert json_out(capsys)["admission_cause"] == "injured"
    assert run_cli(patient_db, *REPORT[:2], "intake-003", *REPORT[3:]) == 0
    assert (
        run_cli(
            patient_db,
            "intake",
            "close",
            "intake-003",
            "--actor",
            "ada",
            "--outcome",
            "referred",
            "--reason",
            "specialist centre",
        )
        == 0
    )
