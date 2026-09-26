"""Diet CLI: plan lifecycle, items, supplements, ration output."""

from __future__ import annotations

import pytest

from helpers import admit_patient_cli, json_out, json_rows, run_cli, run_cli_json


def _seed_plan(db: str) -> None:
    assert (
        run_cli(
            db,
            "diet",
            "plan-add",
            "--actor",
            "ada",
            "--species",
            "red-kite",
            "--name",
            "Kite recovery",
        )
        == 0
    )
    assert (
        run_cli(
            db,
            "diet",
            "item-add",
            "--actor",
            "ada",
            "--plan",
            "kite-recovery",
            "--food",
            "Mouse",
            "--grams-per-kg-milli",
            "50000",
        )
        == 0
    )


def test_diet_cli_flow(patient_db: str, capsys: pytest.CaptureFixture[str]) -> None:
    _seed_plan(patient_db)
    capsys.readouterr()
    assert run_cli_json(patient_db, "diet", "plan-list") == 0
    assert json_rows(capsys)[0]["slug"] == "kite-recovery"
    assert (
        run_cli(
            patient_db,
            "diet",
            "supplement-add",
            "--actor",
            "ada",
            "--plan",
            "kite-recovery",
            "--name",
            "Calcium",
            "--dose-milli",
            "250",
            "--unit",
            "gram",
            "--frequency",
            "daily",
        )
        == 0
    )
    assert "Calcium" in capsys.readouterr().out
    assert run_cli_json(patient_db, "diet", "item-list", "kite-recovery") == 0
    assert json_rows(capsys)[0]["food_name"] == "Mouse"
    assert run_cli_json(patient_db, "diet", "supplement-list", "kite-recovery") == 0
    assert json_rows(capsys)[0]["frequency"] == "daily"


def test_diet_cli_ration_and_toggle(patient_db: str, capsys: pytest.CaptureFixture[str]) -> None:
    _seed_plan(patient_db)
    assert admit_patient_cli(patient_db, extra=("--weight-g", "2000")) == 0
    capsys.readouterr()
    assert run_cli_json(patient_db, "diet", "ration", "kite-001", "--plan", "kite-recovery") == 0
    payload = json_out(capsys)
    assert payload["total_milli_g"] == 100000
    assert payload["lines"][0]["food_name"] == "Mouse"
    assert run_cli(patient_db, "diet", "plan-deactivate", "--actor", "ada", "kite-recovery") == 0
    assert "inactive" in capsys.readouterr().out
    assert run_cli(patient_db, "diet", "ration", "kite-001", "--plan", "kite-recovery") == 1
    assert "invalid_transition" in capsys.readouterr().err
    assert run_cli(patient_db, "diet", "plan-activate", "--actor", "ada", "kite-recovery") == 0


def test_diet_cli_empty_list_exit(patient_db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(patient_db, "diet", "plan-list") == 1
    assert "no diet plans" in capsys.readouterr().out
