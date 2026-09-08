"""Research project commands."""

from __future__ import annotations

import pytest

from helpers import add_person_cli, json_out, json_rows, run_cli, run_cli_json


def add_project_cli(db: str) -> int:
    assert add_person_cli(db) == 0
    return run_cli(
        db,
        "research",
        "project-add",
        "--actor",
        "ada",
        "--name",
        "Kite diet study",
        "--lead",
        "vera-vet",
        "--ethics-body",
        "University Ethics Board",
        "--ethics-approved-on",
        "2026-01-01",
        "--ethics-expires-on",
        "2027-01-01",
        "--starts-on",
        "2026-02-01",
    )


def test_project_add_list_show(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(db, "research", "project-list") == 1
    capsys.readouterr()
    assert add_project_cli(db) == 0
    assert "kite-diet-study" in capsys.readouterr().out
    assert run_cli_json(db, "research", "project-list", "--as-of", "2026-06-01") == 0
    assert json_rows(capsys)[0]["ethics_validity"] == "valid"
    assert (
        run_cli_json(db, "research", "project-show", "kite-diet-study", "--as-of", "2027-06-01")
        == 0
    )
    assert json_out(capsys)["ethics_validity"] == "expired"


def test_project_status_command(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert add_project_cli(db) == 0
    capsys.readouterr()
    assert (
        run_cli(
            db,
            "research",
            "project-status",
            "kite-diet-study",
            "--actor",
            "ada",
            "--to",
            "active",
            "--on",
            "2026-02-01",
        )
        == 0
    )
    assert "active" in capsys.readouterr().out
