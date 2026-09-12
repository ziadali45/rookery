"""Incident CLI commands end to end."""

from __future__ import annotations

import pytest

from helpers import add_person_cli, json_out, json_rows, run_cli, run_cli_json


def test_incident_commands(patient_db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert (
        add_person_cli(patient_db, name="Ken Keeper", email="ken@example.org", role="keeper") == 0
    )
    capsys.readouterr()
    assert (
        run_cli(
            patient_db,
            "incident",
            "report",
            "inc-001",
            "--actor",
            "ada",
            "--kind",
            "near-miss",
            "--severity",
            "low",
            "--occurred-at",
            "2026-12-27T08:00:00Z",
            "--reported-by",
            "ken-keeper",
            "--description",
            "Latch found open",
            "--enclosure",
            "north-aviary",
        )
        == 0
    )
    capsys.readouterr()
    assert run_cli_json(patient_db, "incident", "list", "--status", "open") == 0
    assert [row["code"] for row in json_rows(capsys)] == ["inc-001"]
    assert (
        run_cli_json(
            patient_db,
            "incident",
            "action",
            "inc-001",
            "--actor",
            "ada",
            "--title",
            "Replace latch",
            "--owner",
            "ken-keeper",
            "--due",
            "2026-12-31",
        )
        == 0
    )
    action_id = json_out(capsys)["id"]
    assert run_cli(patient_db, "incident", "close", "inc-001", "--actor", "ada", "--note", "x") == 1
    capsys.readouterr()
    assert (
        run_cli(
            patient_db,
            "incident",
            "finish-action",
            str(action_id),
            "--actor",
            "ada",
            "--to",
            "done",
        )
        == 0
    )
    capsys.readouterr()
    assert (
        run_cli(
            patient_db,
            "incident",
            "close",
            "inc-001",
            "--actor",
            "ada",
            "--note",
            "latch replaced",
        )
        == 0
    )
    capsys.readouterr()
    assert run_cli_json(patient_db, "incident", "rates") == 0
    assert json_rows(capsys)[0]["share_basis_points"] == 10000
