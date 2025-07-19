"""Obligation commands."""

from __future__ import annotations

import pytest

from helpers import json_rows, run_cli, run_cli_json


def test_obligation_commands(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(db, "compliance", "obligation-list") == 1
    capsys.readouterr()
    assert (
        run_cli(
            db,
            "compliance",
            "obligation-add",
            "--actor",
            "ada",
            "--title",
            "Annual permit return",
            "--owner",
            "ada",
            "--due-on",
            "2027-01-31",
            "--recurrence",
            "annual",
        )
        == 0
    )
    assert "annual-permit-return due 2027-01-31" in capsys.readouterr().out
    assert run_cli_json(db, "compliance", "obligation-list", "--status", "open") == 0
    assert json_rows(capsys)[0]["recurrence"] == "annual"
    assert (
        run_cli(
            db,
            "compliance",
            "obligation-close",
            "annual-permit-return",
            "--actor",
            "ada",
            "--to",
            "done",
            "--on",
            "2027-01-15",
        )
        == 0
    )
    assert "done" in capsys.readouterr().out
    assert run_cli(db, "compliance", "obligation-overdue", "--as-of", "2027-02-01") == 1
