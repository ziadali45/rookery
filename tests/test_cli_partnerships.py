import pytest

from helpers_cli import json_rows, run_cli, run_cli_json


def _add_partner(db: str) -> None:
    assert (
        run_cli(
            db,
            "partners",
            "add",
            "--actor",
            "ada",
            "--name",
            "Riverside Rescue",
            "--kind",
            "rescue-centre",
            "--contact-email",
            "sam@riverside.example.org",
        )
        == 0
    )


def test_partner_commands(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    _add_partner(db)
    assert "riverside-rescue" in capsys.readouterr().out
    assert run_cli_json(db, "partners", "list", "--status", "active") == 0
    assert json_rows(capsys)[0]["kind"] == "rescue-centre"
    assert run_cli(db, "partners", "show", "riverside-rescue") == 0
    capsys.readouterr()
    assert (
        run_cli(db, "partners", "status", "riverside-rescue", "--actor", "ada", "--to", "paused")
        == 0
    )
    assert "paused" in capsys.readouterr().out
