"""Sample collection commands."""

from __future__ import annotations

import pytest

from helpers import json_rows, run_cli, run_cli_json
from test_cli_research import add_project_cli


def activate_cli(db: str) -> None:
    assert add_project_cli(db) == 0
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


def test_sample_collect_and_list(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    activate_cli(db)
    capsys.readouterr()
    assert run_cli(db, "research", "sample-list") == 1
    capsys.readouterr()
    assert (
        run_cli(
            db,
            "research",
            "sample-collect",
            "--actor",
            "ada",
            "--project",
            "kite-diet-study",
            "--sample-type",
            "blood",
            "--collected-on",
            "2026-03-01",
            "--collected-by",
            "vera-vet",
            "--quantity-milli",
            "2500",
            "--unit",
            "ml",
        )
        == 0
    )
    assert "sample 1 blood collected" in capsys.readouterr().out
    assert run_cli_json(db, "research", "sample-list", "--status", "collected") == 0
    assert json_rows(capsys)[0]["quantity_milli"] == 2500
