"""Anonymised export command states its anonymisation."""

from __future__ import annotations

import pytest

from helpers import json_out, run_cli, run_cli_json


def test_export_command(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(db, "research", "export-anonymised", "--as-of", "2026-06-01") == 0
    assert "Aggregated counts only" in capsys.readouterr().out
    assert run_cli_json(db, "research", "export-anonymised", "--as-of", "2026-06-01") == 0
    payload = json_out(capsys)
    assert payload["generated_on"] == "2026-06-01"
    assert payload["species_outcomes"] == []
