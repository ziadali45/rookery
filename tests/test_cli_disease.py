"""Disease CLI: condition verbs through the real entry point."""

from __future__ import annotations

import pytest

from helpers_cli import json_rows, run_cli, run_cli_json


def test_condition_add_list_show(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(db, "disease", "condition-list") == 1
    capsys.readouterr()
    assert (
        run_cli(
            db,
            "disease",
            "condition-add",
            "--actor",
            "ada",
            "--name",
            "Avian influenza",
            "--category",
            "viral",
            "--isolation-days",
            "14",
            "--ppe-level",
            "full",
            "--notifiable",
        )
        == 0
    )
    capsys.readouterr()
    assert run_cli_json(db, "disease", "condition-list", "--category", "viral") == 0
    rows = json_rows(capsys)
    assert rows[0]["slug"] == "avian-influenza"
    assert rows[0]["notifiable"] is True
    assert run_cli(db, "disease", "condition-show", "avian-influenza") == 0
    assert "ppe=full" in capsys.readouterr().out
