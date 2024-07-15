"""Enrichment CLI: catalogue to overdue, text and JSON."""

from __future__ import annotations

import pytest

from helpers import json_rows, run_cli, run_cli_json


def test_enrichment_cli_flow(patient_db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert (
        run_cli(
            patient_db,
            "enrichment",
            "item-add",
            "--actor",
            "ada",
            "--name",
            "Puzzle feeder",
            "--kind",
            "foraging",
            "--habitat",
            "aviary",
            "--lifespan-days",
            "7",
        )
        == 0
    )
    assert (
        run_cli(
            patient_db,
            "people",
            "add",
            "--actor",
            "ada",
            "--name",
            "Kim Keeper",
            "--email",
            "kim@example.org",
            "--role",
            "keeper",
            "--joined-on",
            "2026-01-05",
        )
        == 0
    )
    capsys.readouterr()
    assert run_cli_json(patient_db, "enrichment", "item-list", "--habitat", "aviary") == 0
    assert json_rows(capsys)[0]["slug"] == "puzzle-feeder"
    assert (
        run_cli(
            patient_db,
            "enrichment",
            "rotate",
            "--actor",
            "ada",
            "--enclosure",
            "north-aviary",
            "--item",
            "puzzle-feeder",
            "--on",
            "2026-12-22",
        )
        == 0
    )
    assert "rotation 1" in capsys.readouterr().out
    assert (
        run_cli(
            patient_db,
            "enrichment",
            "session",
            "1",
            "--actor",
            "ada",
            "--observer",
            "kim-keeper",
            "--on",
            "2026-12-22",
            "--engagement",
            "4",
        )
        == 0
    )
    capsys.readouterr()
    assert run_cli_json(patient_db, "enrichment", "session-list", "1") == 0
    assert json_rows(capsys)[0]["engagement"] == 4
    assert run_cli_json(patient_db, "enrichment", "rotation-list", "--active-only") == 0
    assert json_rows(capsys)[0]["expires_on"] == "2026-12-29"
    assert run_cli_json(patient_db, "enrichment", "overdue", "--on", "2027-01-01") == 0
    assert json_rows(capsys)[0]["days_overdue"] == 3
    assert (
        run_cli(patient_db, "enrichment", "remove", "--actor", "ada", "1", "--on", "2026-12-23")
        == 0
    )
    assert "removed" in capsys.readouterr().out
    assert run_cli(patient_db, "enrichment", "overdue", "--on", "2027-01-01") == 1
