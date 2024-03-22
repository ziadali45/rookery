"""Training CLI: course, session, enrolment, attendance, hours."""

from __future__ import annotations

import pytest

from helpers import add_person_cli, json_out, json_rows, run_cli, run_cli_json


def test_training_commands(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert add_person_cli(db) == 0
    assert add_person_cli(db, name="Ken Keeper", email="ken@example.org", role="keeper") == 0
    assert (
        run_cli(
            db,
            "people",
            "qualify",
            "vera-vet",
            "--actor",
            "ada",
            "--kind",
            "medication",
            "--issued-on",
            "2026-02-01",
            "--expires-on",
            "2027-02-01",
        )
        == 0
    )
    capsys.readouterr()
    assert (
        run_cli(
            db,
            "course",
            "create",
            "--actor",
            "ada",
            "--title",
            "Medication Handling",
            "--qualification",
            "medication",
            "--validity-days",
            "365",
        )
        == 0
    )
    capsys.readouterr()
    assert (
        run_cli(
            db,
            "session",
            "schedule",
            "med-2026-12",
            "--actor",
            "ada",
            "--course",
            "medication-handling",
            "--trainer",
            "vera-vet",
            "--starts-at",
            "2026-12-20T09:00:00Z",
            "--ends-at",
            "2026-12-20T12:00:00Z",
            "--capacity",
            "8",
        )
        == 0
    )
    capsys.readouterr()
    assert (
        run_cli(db, "enrol", "add", "med-2026-12", "--actor", "ada", "--person", "ken-keeper") == 0
    )
    capsys.readouterr()
    assert run_cli_json(db, "enrol", "list", "med-2026-12") == 0
    assert json_rows(capsys)[0]["status"] == "enrolled"
    assert (
        run_cli_json(
            db,
            "session",
            "complete",
            "med-2026-12",
            "--actor",
            "ada",
            "--present",
            "ken-keeper",
        )
        == 0
    )
    assert json_out(capsys)["qualifications_granted"] == 1
    assert (
        run_cli(
            db,
            "volunteer",
            "log",
            "--actor",
            "ada",
            "--person",
            "ken-keeper",
            "--on",
            "2026-12-21",
            "--minutes",
            "240",
            "--activity",
            "aviary cleaning",
        )
        == 0
    )
    capsys.readouterr()
    assert run_cli_json(db, "volunteer", "recognition") == 0
    assert json_rows(capsys)[0]["total_hours"] == 4
