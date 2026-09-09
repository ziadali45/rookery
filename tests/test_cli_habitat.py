import pytest

from helpers_cli import json_out, json_rows, run_cli, run_cli_json


def _add_zone(db: str) -> None:
    assert (
        run_cli(
            db,
            "habitat",
            "zone-add",
            "--actor",
            "ada",
            "--name",
            "North Pond",
            "--kind",
            "pond",
            "--area-sqm",
            "2400",
        )
        == 0
    )


def test_zone_commands(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(db, "habitat", "zone-list") == 1
    capsys.readouterr()
    _add_zone(db)
    capsys.readouterr()
    assert run_cli_json(db, "habitat", "zone-list", "--kind", "pond") == 0
    assert json_rows(capsys)[0]["slug"] == "north-pond"
    assert run_cli_json(db, "habitat", "zone-show", "north-pond") == 0
    assert json_out(capsys)["area_sqm"] == 2400
    assert (
        run_cli(db, "habitat", "zone-status", "north-pond", "--actor", "ada", "--to", "resting")
        == 0
    )
    assert "resting" in capsys.readouterr().out
    assert run_cli_json(db, "habitat", "zone-list", "--status", "active") == 1
