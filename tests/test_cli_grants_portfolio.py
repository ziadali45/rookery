import pytest

from helpers import add_grant_cli, json_out, run_cli, run_cli_json

SLUG = "river-trust-aviary-roof"


def test_grant_portfolio_command(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli_json(db, "grant", "portfolio") == 0
    assert json_out(capsys)["grant_count"] == 0
    assert add_grant_cli(db) == 0
    run_cli(db, "grant", "status", SLUG, "--actor", "ada", "--to", "awarded")
    capsys.readouterr()
    assert run_cli_json(db, "grant", "portfolio") == 0
    row = json_out(capsys)
    assert (row["grant_count"], row["awarded_count"]) == (1, 1)
    assert row["remaining_cents"] == 500000
