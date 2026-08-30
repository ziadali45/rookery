import pytest

from helpers import json_rows, run_cli, run_cli_json

SITE_ADD = (
    "release",
    "site",
    "add",
    "--actor",
    "ada",
    "--name",
    "High Aviary",
    "--habitat",
    "aviary",
)


def test_release_site_cli_round_trip(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(db, "release", "site", "list") == 1
    assert "no release sites yet" in capsys.readouterr().out
    assert run_cli(db, *SITE_ADD, "--latitude-microdeg", "53800000") == 2
    assert "given together" in capsys.readouterr().err
    assert run_cli(db, *SITE_ADD) == 0
    assert "added release site high-aviary" in capsys.readouterr().out
    assert run_cli_json(db, "release", "site", "list", "--status", "active") == 0
    assert json_rows(capsys)[0]["slug"] == "high-aviary"
    assert run_cli(db, "release", "site", "retire", "high-aviary", "--actor", "ada") == 0
    assert "retired release site high-aviary" in capsys.readouterr().out
    assert run_cli(db, "release", "site", "list", "--status", "active") == 1
