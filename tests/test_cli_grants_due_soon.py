import pytest

from helpers import add_grant_cli, json_rows, run_cli, run_cli_json

SLUG = "river-trust-aviary-roof"


def test_grant_due_soon_command(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert add_grant_cli(db) == 0
    run_cli(
        db,
        "grant",
        "deadline",
        SLUG,
        "--actor",
        "ada",
        "--label",
        "Interim",
        "--due-on",
        "2027-06-30",
    )
    capsys.readouterr()
    assert run_cli_json(db, "grant", "due-soon", "--as-of", "2027-06-01") == 0
    rows = json_rows(capsys)
    assert rows[0]["label"] == "Interim"
    assert rows[0]["days_left"] == 29
    assert run_cli(db, "grant", "due-soon", "--as-of", "2027-05-01") == 1
