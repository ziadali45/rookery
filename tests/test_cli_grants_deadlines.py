import pytest

from helpers import add_grant_cli, json_rows, run_cli, run_cli_json

SLUG = "river-trust-aviary-roof"


def test_grant_deadline_commands(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert add_grant_cli(db) == 0
    capsys.readouterr()
    assert (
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
        == 0
    )
    capsys.readouterr()
    assert run_cli_json(db, "grant", "deadlines", "--grant", SLUG) == 0
    rows = json_rows(capsys)
    assert [(r["label"], r["due_on"]) for r in rows] == [("Interim", "2027-06-30")]
