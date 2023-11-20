import pytest

from helpers import json_rows, run_cli, run_cli_json


def test_donor_cli_round_trip(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(db, "donor", "list") == 1
    assert "no donors yet" in capsys.readouterr().out
    add = ("donor", "add", "--actor", "ada", "--name", "Moor Trust")
    assert run_cli(db, *add, "--email", "gifts@example.org") == 0
    assert "added donor moor-trust" in capsys.readouterr().out
    assert run_cli(db, *add) == 1
    assert "conflict" in capsys.readouterr().err
    assert run_cli_json(db, "donor", "list") == 0
    assert json_rows(capsys)[0]["slug"] == "moor-trust"
