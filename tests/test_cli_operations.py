"""Operations CLI: doctor exit codes in text and JSON."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from helpers import add_species_cli, json_rows, run_cli, run_cli_json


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


def test_audit_list_show_export(
    db: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert add_species_cli(db) == 0
    capsys.readouterr()
    assert run_cli_json(db, "audit", "list", "--entity", "species") == 0
    rows = json_rows(capsys)
    assert rows[0]["entity_id"] == "red-kite"
    assert run_cli(db, "audit", "show", str(rows[0]["id"])) == 0
    assert "ada create species red-kite" in capsys.readouterr().out
    assert run_cli(db, "audit", "export") == 0
    exported = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert exported[0]["actor"] == "ada"
    output = tmp_path / "audit.jsonl"
    assert run_cli(db, "audit", "export", "--output", str(output)) == 0
    assert "wrote" in capsys.readouterr().out
    assert json.loads(output.read_text().splitlines()[0])["entity"] == "species"
    assert run_cli(db, "audit", "list", "--actor", "nobody") == 1


def test_backup_and_restore_cli(
    db: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert add_species_cli(db) == 0
    backup = str(tmp_path / "centre.bak.db")
    capsys.readouterr()
    assert run_cli_json(db, "backup", backup) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["sha256"]
    assert run_cli(db, "backup", backup) == 1
    capsys.readouterr()
    restored = str(tmp_path / "restored.db")
    assert run_cli(restored, "restore", backup) == 0
    assert "restored" in capsys.readouterr().out
    assert run_cli(restored, "species", "list") == 0
    assert "red-kite" in capsys.readouterr().out
    assert run_cli(restored, "restore", backup) == 1


def test_export_import_cli(db: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert add_species_cli(db) == 0
    bundle = str(tmp_path / "bundle.json")
    capsys.readouterr()
    assert run_cli(db, "export", "--output", bundle) == 0
    assert "exported" in capsys.readouterr().out
    target = str(tmp_path / "target.db")
    assert run_cli(target, "init") == 0
    capsys.readouterr()
    assert run_cli(target, "import", bundle, "--actor", "ada", "--dry-run") == 0
    assert "valid" in capsys.readouterr().out
    assert run_cli(target, "species", "list") == 1
    capsys.readouterr()
    assert run_cli(target, "import", bundle, "--actor", "ada") == 0
    assert "imported" in capsys.readouterr().out
    assert run_cli(target, "species", "list") == 0
    assert "red-kite" in capsys.readouterr().out
    broken = tmp_path / "broken.json"
    broken.write_text("{not json")
    assert run_cli(target, "import", str(broken), "--actor", "ada") == 2


def test_export_csv_cli(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    assert run_cli(db, "export", "--csv", "patients") == 0
    assert capsys.readouterr().out.startswith("code,name,species,")
    assert run_cli_json(db, "export", "--csv", "patients") == 2
    assert "invalid_input" in capsys.readouterr().err
