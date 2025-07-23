"""Publication commands."""

from __future__ import annotations

import pytest

from helpers import json_rows, run_cli, run_cli_json


def test_publication_commands(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(db, "research", "publication-list") == 1
    capsys.readouterr()
    assert (
        run_cli(
            db,
            "research",
            "publication-add",
            "--actor",
            "ada",
            "--title",
            "Kite diet in care",
            "--authors",
            "Vera Vet",
            "--venue",
            "Rehab Journal",
        )
        == 0
    )
    assert "kite-diet-in-care draft" in capsys.readouterr().out
    assert (
        run_cli(
            db,
            "research",
            "publication-status",
            "kite-diet-in-care",
            "--actor",
            "ada",
            "--to",
            "submitted",
        )
        == 0
    )
    capsys.readouterr()
    assert run_cli_json(db, "research", "publication-list", "--status", "submitted") == 0
    assert json_rows(capsys)[0]["venue"] == "Rehab Journal"
