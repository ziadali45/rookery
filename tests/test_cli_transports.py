import pytest

from helpers import add_person_cli, json_out, json_rows, run_cli, run_cli_json
from test_cli_intake import REPORT


def test_transport_cli_lifecycle(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert add_person_cli(db, name="Kim Keeper", email="kim@example.org", role="keeper") == 0
    assert (
        run_cli(
            db,
            "people",
            "qualify",
            "kim-keeper",
            "--actor",
            "ada",
            "--kind",
            "driving",
            "--issued-on",
            "2025-06-01",
            "--expires-on",
            "2028-06-01",
        )
        == 0
    )
    assert run_cli(db, *REPORT) == 0
    capsys.readouterr()
    assert (
        run_cli_json(
            db,
            "transport",
            "assign",
            "trip-001",
            "--actor",
            "ada",
            "--intake",
            "intake-001",
            "--person",
            "kim-keeper",
            "--pickup-at",
            "2026-12-20T11:00:00+00:00",
            "--vehicle",
            "van 2",
        )
        == 0
    )
    assert json_out(capsys)["status"] == "assigned"
    assert run_cli_json(db, "transport", "list", "--person", "kim-keeper") == 0
    assert [row["code"] for row in json_rows(capsys)] == ["trip-001"]
    for status in ("en-route", "arrived", "completed"):
        assert run_cli(db, "transport", "move", "trip-001", "--to", status, "--actor", "ada") == 0
    capsys.readouterr()
    assert run_cli_json(db, "transport", "show", "trip-001") == 0
    assert json_out(capsys)["status"] == "completed"
