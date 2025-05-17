"""Sample status and custody commands."""

from __future__ import annotations

import pytest

from helpers import json_rows, run_cli, run_cli_json
from test_cli_research_samples import activate_cli


def test_sample_status_and_custody(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    activate_cli(db)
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
    capsys.readouterr()
    assert (
        run_cli(
            db,
            "research",
            "sample-status",
            "1",
            "--actor",
            "ada",
            "--to",
            "stored",
            "--holder",
            "Freezer A",
            "--on",
            "2026-03-02",
        )
        == 0
    )
    assert "sample 1 stored" in capsys.readouterr().out
    assert run_cli_json(db, "research", "custody-list", "1") == 0
    assert [row["event"] for row in json_rows(capsys)] == ["collected", "received"]
    assert run_cli(db, "research", "custody-list", "99") == 1
