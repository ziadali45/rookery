import pytest

from helpers import add_grant_cli, json_rows, run_cli, run_cli_json

SLUG = "river-trust-aviary-roof"


def test_grant_expiring_command(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert add_grant_cli(db) == 0
    run_cli(db, "grant", "status", SLUG, "--actor", "ada", "--to", "awarded")
    capsys.readouterr()
    assert run_cli_json(db, "grant", "expiring", "--as-of", "2027-12-01") == 0
    rows = json_rows(capsys)
    assert rows[0]["slug"] == SLUG
    assert rows[0]["days_left"] == 30
    assert run_cli(db, "grant", "expiring", "--as-of", "2027-01-01") == 1
