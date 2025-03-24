"""Disease CLI: condition verbs through the real entry point."""

from __future__ import annotations

from pathlib import Path

import pytest

from helpers_cli import (
    add_person_cli,
    add_species_cli,
    admit_patient_cli,
    json_rows,
    run_cli,
    run_cli_json,
)
from helpers_disease import disease_store, make_diagnosis
from rookery.store import Store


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


def test_isolate_list_and_breach(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    store = Store(Path(db))
    disease_store(store)
    make_diagnosis(store, status="confirmed")
    store.close()
    assert run_cli(db, "disease", "isolate", "1", "--actor", "ada", "--on", "2026-12-28") == 0
    assert "isolation 1 until 2027-01-11" in capsys.readouterr().out
    assert run_cli_json(db, "disease", "isolations", "--status", "active") == 0
    assert json_rows(capsys)[0]["patient_code"] == "kite-001"
    assert (
        run_cli(db, "disease", "isolation-breach", "1", "--actor", "ada", "--reason", "shared kit")
        == 0
    )
    assert "breached" in capsys.readouterr().out


def test_clearance_and_contacts_cli(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    store = Store(Path(db))
    disease_store(store)
    make_diagnosis(store, status="confirmed")
    store.close()
    assert (
        run_cli(
            db,
            "disease",
            "clearance",
            "1",
            "--actor",
            "ada",
            "--on",
            "2026-12-28",
            "--by",
            "vera-vet",
            "--result",
            "negative",
        )
        == 0
    )
    assert "clearance 1 negative" in capsys.readouterr().out
    assert run_cli_json(db, "disease", "clearance-tests", "1") == 0
    assert json_rows(capsys)[0]["result"] == "negative"
    assert run_cli(db, "disease", "contacts", "1") == 1


def test_outbreak_and_report_cli(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    store = Store(Path(db))
    disease_store(store)
    make_diagnosis(store, status="confirmed")
    store.close()
    assert run_cli(db, "disease", "outbreak-check", "avian-influenza", "--as-of", "2026-12-28") == 0
    assert "cases=1/3" in capsys.readouterr().out
    assert run_cli(db, "disease", "outbreaks") == 1
    capsys.readouterr()
    assert run_cli_json(db, "disease", "cases") == 0
    assert json_rows(capsys)[0]["confirmed"] == 1
    assert run_cli(db, "disease", "pressure", "--as-of", "2026-12-28") == 0
    assert "active=0" in capsys.readouterr().out
    assert run_cli_json(db, "disease", "notifiable") == 0
    assert json_rows(capsys)[0]["patient_code"] == "kite-001"
    assert run_cli(db, "disease", "clearance-pending", "--as-of", "2026-12-28") == 1
