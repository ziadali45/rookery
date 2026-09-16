import pytest

from helpers import add_grant_cli, json_out, json_rows, run_cli, run_cli_json

SLUG = "river-trust-aviary-roof"


def test_grant_add_list_show(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(db, "grant", "list") == 1
    capsys.readouterr()
    assert add_grant_cli(db) == 0
    assert SLUG in capsys.readouterr().out
    assert run_cli_json(db, "grant", "list") == 0
    rows = json_rows(capsys)
    assert rows[0]["slug"] == SLUG
    assert rows[0]["remaining_cents"] == 500000
    assert run_cli_json(db, "grant", "show", SLUG) == 0
    assert json_out(capsys)["status"] == "applied"
    assert run_cli(db, "grant", "show", "ghost") == 1
