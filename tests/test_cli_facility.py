"""Facility CLI: maintenance, inspection, and cleaning commands."""

from __future__ import annotations

import pytest

from helpers import json_out, json_rows, run_cli, run_cli_json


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
