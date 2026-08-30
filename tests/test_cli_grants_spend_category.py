import pytest

from helpers import add_grant_cli, run_cli, run_cli_json

SLUG = "river-trust-aviary-roof"


def test_grant_spend_by_category_command(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert add_grant_cli(db) == 0
    run_cli(db, "grant", "status", SLUG, "--actor", "ada", "--to", "awarded")
    capsys.readouterr()
    assert run_cli(db, "grant", "spend-by-category", SLUG) == 1
    assert run_cli_json(db, "grant", "spend-by-category", "ghost") == 1
