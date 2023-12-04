"""Operations CLI: doctor exit codes in text and JSON."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from helpers import run_cli, run_cli_json


def test_doctor_healthy_and_missing(
    db: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    capsys.readouterr()
    assert run_cli(db, "doctor") == 0
    assert "integrity" in capsys.readouterr().out
    missing = str(tmp_path / "missing.db")
    assert run_cli_json(missing, "doctor") == 2
    payload = json.loads(capsys.readouterr().out)
    assert payload["healthy"] is False
    assert payload["findings"][0]["check"] == "exists"
    assert not Path(missing).exists()
