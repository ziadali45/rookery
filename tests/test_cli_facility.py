"""Facility CLI: maintenance, inspection, and cleaning commands."""

from __future__ import annotations

import pytest

from helpers import add_person_cli, json_out, json_rows, run_cli, run_cli_json


def test_maintenance_commands(patient_db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(patient_db, "maintenance", "list") == 1
    capsys.readouterr()
    assert (
        run_cli(
            patient_db,
            "maintenance",
            "create",
            "wo-001",
            "--actor",
            "ada",
            "--enclosure",
            "north-aviary",
            "--title",
            "Repair mesh",
            "--due",
            "2026-12-30",
            "--priority",
            "critical",
        )
        == 0
    )
    capsys.readouterr()
    assert run_cli_json(patient_db, "maintenance", "show", "wo-001") == 0
    assert json_out(capsys)["priority"] == "critical"
    assert run_cli_json(patient_db, "maintenance", "overdue", "--on", "2026-12-31") == 0
    assert [row["code"] for row in json_rows(capsys)] == ["wo-001"]
    assert (
        run_cli(patient_db, "maintenance", "move", "wo-001", "--actor", "ada", "--to", "done") == 0
    )
    capsys.readouterr()
    assert run_cli_json(patient_db, "maintenance", "summary", "--on", "2026-12-31") == 0
    assert json_rows(capsys)[0]["completed_orders"] == 1


def test_inspect_and_clean_commands(patient_db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert (
        add_person_cli(patient_db, name="Ken Keeper", email="ken@example.org", role="keeper") == 0
    )
    capsys.readouterr()
    assert run_cli_json(patient_db, "clean", "due", "--on", "2026-12-28") == 0
    assert json_rows(capsys)[0]["days_since"] is None
    assert (
        run_cli(
            patient_db,
            "inspect",
            "record",
            "insp-001",
            "--actor",
            "ada",
            "--enclosure",
            "north-aviary",
            "--inspector",
            "ken-keeper",
            "--on",
            "2026-12-28",
            "--item",
            "mesh=pass",
            "--item",
            "locks=fail:latch bent",
            "--findings",
            "latch broken",
        )
        == 0
    )
    capsys.readouterr()
    assert run_cli_json(patient_db, "inspect", "list", "--result", "fail") == 0
    assert [row["code"] for row in json_rows(capsys)] == ["insp-001"]
    assert run_cli_json(patient_db, "inspect", "items", "insp-001") == 0
    assert [row["item"] for row in json_rows(capsys)] == ["mesh", "locks"]
    assert (
        run_cli(
            patient_db,
            "clean",
            "record",
            "--actor",
            "ada",
            "--enclosure",
            "north-aviary",
            "--by",
            "ken-keeper",
            "--on",
            "2026-12-28",
            "--kind",
            "routine",
        )
        == 0
    )
    capsys.readouterr()
    assert run_cli(patient_db, "clean", "due", "--on", "2026-12-29") == 1
