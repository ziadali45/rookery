import pytest

from helpers import add_grant_cli, json_rows, run_cli_json


def test_grant_report_command(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert add_grant_cli(db) == 0
    capsys.readouterr()
    assert run_cli_json(db, "grant", "report") == 0
    rows = json_rows(capsys)
    assert rows[0]["group_key"] == "applied"
    assert rows[0]["amount_cents"] == 500000
    assert run_cli_json(db, "grant", "report", "--by", "funder") == 0
    assert json_rows(capsys)[0]["group_key"] == "River Trust"
