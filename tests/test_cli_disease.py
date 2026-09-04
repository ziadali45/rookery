"""Disease CLI: condition verbs through the real entry point."""

from __future__ import annotations

import pytest

from helpers_cli import (
    add_person_cli,
    add_species_cli,
    admit_patient_cli,
    json_rows,
    run_cli,
    run_cli_json,
)


def test_condition_add_list_show(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(db, "disease", "condition-list") == 1
    capsys.readouterr()
    assert (
        run_cli(
            db,
            "disease",
            "condition-add",
            "--actor",
            "ada",
            "--name",
            "Avian influenza",
            "--category",
            "viral",
            "--isolation-days",
            "14",
            "--ppe-level",
            "full",
            "--notifiable",
        )
        == 0
    )
    capsys.readouterr()
    assert run_cli_json(db, "disease", "condition-list", "--category", "viral") == 0
    rows = json_rows(capsys)
    assert rows[0]["slug"] == "avian-influenza"
    assert rows[0]["notifiable"] is True
    assert run_cli(db, "disease", "condition-show", "avian-influenza") == 0
    assert "ppe=full" in capsys.readouterr().out


def test_diagnose_list_and_confirm(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert add_species_cli(db) == 0
    assert admit_patient_cli(db) == 0
    assert add_person_cli(db) == 0
    assert (
        run_cli(
            db,
            "disease",
            "condition-add",
            "--actor",
            "ada",
            "--name",
            "Avian influenza",
            "--category",
            "viral",
            "--isolation-days",
            "14",
        )
        == 0
    )
    capsys.readouterr()
    assert (
        run_cli(
            db,
            "disease",
            "diagnose",
            "--actor",
            "ada",
            "--patient",
            "kite-001",
            "--condition",
            "avian-influenza",
            "--on",
            "2026-12-28",
            "--by",
            "vera-vet",
        )
        == 0
    )
    assert "diagnosis 1 suspected" in capsys.readouterr().out
    assert (
        run_cli(db, "disease", "diagnosis-status", "1", "--actor", "ada", "--to", "confirmed") == 0
    )
    capsys.readouterr()
    assert run_cli_json(db, "disease", "diagnoses", "--patient", "kite-001") == 0
    assert json_rows(capsys)[0]["status"] == "confirmed"
