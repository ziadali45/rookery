import pytest

from helpers_cli import json_rows, run_cli, run_cli_json
from test_cli_habitat import _add_zone


def test_trap_commands(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    _add_zone(db)
    capsys.readouterr()
    assert (
        run_cli(
            db,
            "traps",
            "deploy",
            "--actor",
            "ada",
            "--name",
            "Pond Cam One",
            "--zone",
            "north-pond",
            "--on",
            "2026-06-01",
            "--battery-percent",
            "90",
        )
        == 0
    )
    assert "pond-cam-one" in capsys.readouterr().out
    assert run_cli_json(db, "traps", "list", "--zone", "north-pond") == 0
    assert json_rows(capsys)[0]["status"] == "deployed"
    assert run_cli(db, "traps", "battery", "pond-cam-one", "--actor", "ada", "--percent", "20") == 0
    capsys.readouterr()
    assert run_cli(db, "traps", "low-battery") == 1
    capsys.readouterr()
    assert (
        run_cli(
            db,
            "traps",
            "capture-record",
            "--actor",
            "ada",
            "--trap",
            "pond-cam-one",
            "--captured-at",
            "2026-06-20T03:15:00+00:00",
            "--count",
            "2",
            "--confidence",
            "possible",
        )
        == 0
    )
    assert "unidentified" in capsys.readouterr().out
    assert run_cli_json(db, "traps", "capture-list", "--trap", "pond-cam-one") == 0
    assert json_rows(capsys)[0]["individual_count"] == 2
    assert run_cli(db, "traps", "status", "pond-cam-one", "--actor", "ada", "--to", "stored") == 0
    capsys.readouterr()
    assert run_cli_json(db, "traps", "captures-by-zone") == 0
    assert json_rows(capsys)[0]["captures"] == 1
