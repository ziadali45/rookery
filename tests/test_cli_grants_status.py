import pytest

from helpers import add_grant_cli, json_out, run_cli, run_cli_json

SLUG = "river-trust-aviary-roof"


def test_grant_status_command(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert add_grant_cli(db) == 0
    capsys.readouterr()
    assert run_cli_json(db, "grant", "status", SLUG, "--actor", "ada", "--to", "awarded") == 0
    assert json_out(capsys)["status"] == "awarded"
    assert run_cli(db, "grant", "status", SLUG, "--actor", "ada", "--to", "declined") == 1
