import pytest

from helpers import add_grant_cli, json_rows, run_cli, run_cli_json

SLUG = "river-trust-aviary-roof"


def test_grant_submit_and_overdue(db: str, capsys: pytest.CaptureFixture[str]) -> None:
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
    assert run_cli_json(db, "grant", "overdue", "--as-of", "2027-07-10") == 0
    assert json_rows(capsys)[0]["days_overdue"] == 10
    assert (
        run_cli(
            db,
            "grant",
            "submit",
            SLUG,
            "--actor",
            "ada",
            "--label",
            "Interim",
            "--on",
            "2027-07-10",
        )
        == 0
    )
    capsys.readouterr()
    assert run_cli(db, "grant", "overdue", "--as-of", "2027-07-10") == 1
