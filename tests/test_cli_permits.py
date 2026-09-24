"""Permit CLI: add, list, and show in text and JSON."""

from __future__ import annotations

import pytest

from helpers import add_species_cli, json_out, json_rows, run_cli, run_cli_json


def _add(db: str) -> int:
    return run_cli(
        db,
        "permit",
        "add",
        "--actor",
        "ada",
        "--name",
        "Keeping permit 2026",
        "--type",
        "keeping",
        "--authority",
        "Wildlife Agency",
        "--issued-on",
        "2026-01-01",
        "--expires-on",
        "2027-01-01",
    )


def test_permit_add_list_show(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(db, "permit", "list") == 1
    capsys.readouterr()
    assert _add(db) == 0
    assert "keeping-permit-2026" in capsys.readouterr().out
    assert run_cli_json(db, "permit", "list", "--as-of", "2026-06-01") == 0
    rows = json_rows(capsys)
    assert rows[0]["validity"] == "valid"
    assert run_cli_json(db, "permit", "show", "keeping-permit-2026", "--as-of", "2027-02-01") == 0
    assert json_out(capsys)["validity"] == "expired"


def test_permit_status_command(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert _add(db) == 0
    capsys.readouterr()
    assert (
        run_cli(
            db,
            "permit",
            "status",
            "keeping-permit-2026",
            "--actor",
            "ada",
            "--to",
            "suspended",
            "--reason",
            "review",
        )
        == 0
    )
    assert "suspended" in capsys.readouterr().out
    assert (
        run_cli(db, "permit", "status", "keeping-permit-2026", "--actor", "ada", "--to", "revoked")
        == 2
    )


def test_permit_coverage_commands(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert _add(db) == 0
    assert add_species_cli(db) == 0
    capsys.readouterr()
    assert (
        run_cli(
            db,
            "permit",
            "cover",
            "keeping-permit-2026",
            "--actor",
            "ada",
            "--species",
            "red-kite",
            "--max-individuals",
            "5",
        )
        == 0
    )
    assert "covers red-kite" in capsys.readouterr().out
    assert run_cli_json(db, "permit", "coverage") == 0
    assert json_rows(capsys)[0]["max_individuals"] == 5
    assert (
        run_cli(
            db,
            "permit",
            "uncover",
            "keeping-permit-2026",
            "--actor",
            "ada",
            "--species",
            "red-kite",
        )
        == 0
    )
    capsys.readouterr()
    assert run_cli(db, "permit", "coverage") == 1
