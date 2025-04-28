"""Permit renewal commands."""

from __future__ import annotations

import pytest

from helpers import json_rows, run_cli, run_cli_json
from test_cli_permits import _add


def test_renew_and_history(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert _add(db) == 0
    capsys.readouterr()
    assert run_cli(db, "permit", "renewals", "keeping-permit-2026") == 1
    capsys.readouterr()
    assert (
        run_cli(
            db,
            "permit",
            "renew",
            "keeping-permit-2026",
            "--actor",
            "ada",
            "--renewed-on",
            "2026-12-01",
            "--expires-on",
            "2028-01-01",
            "--reference",
            "REN-1",
        )
        == 0
    )
    assert "renewed until 2028-01-01" in capsys.readouterr().out
    assert run_cli_json(db, "permit", "renewals", "keeping-permit-2026") == 0
    assert json_rows(capsys)[0]["reference"] == "REN-1"
