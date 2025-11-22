import pytest

from helpers import add_person_cli, json_out, json_rows, run_cli, run_cli_json

ADD = (
    "equipment",
    "add",
    "--actor",
    "ada",
    "--name",
    "Incubator One",
    "--category",
    "medical",
    "--acquired-on",
    "2025-03-01",
    "--location",
    "clinic",
    "--calibration-due-on",
    "2026-06-01",
    "--test-due-on",
    "2026-09-01",
)


def test_equipment_cli_lifecycle(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli_json(db, *ADD) == 0
    assert json_out(capsys)["slug"] == "incubator-one"
    assert run_cli_json(db, "equipment", "list", "--category", "medical") == 0
    assert [row["slug"] for row in json_rows(capsys)] == ["incubator-one"]
    assert (
        run_cli(
            db,
            "equipment",
            "test",
            "incubator-one",
            "--actor",
            "ada",
            "--kind",
            "calibration",
            "--result",
            "pass",
            "--on",
            "2026-05-20",
            "--next-due-on",
            "2027-05-20",
        )
        == 0
    )
    capsys.readouterr()
    assert run_cli_json(db, "equipment", "tests", "incubator-one") == 0
    assert [row["result"] for row in json_rows(capsys)] == ["pass"]
    assert run_cli_json(db, "equipment", "timeline", "incubator-one") == 0
    assert [row["kind"] for row in json_rows(capsys)] == ["test:calibration"]
    assert (
        run_cli(
            db,
            "equipment",
            "relocate",
            "incubator-one",
            "--actor",
            "ada",
            "--location",
            "nursery",
        )
        == 0
    )
    capsys.readouterr()
    assert run_cli_json(db, "equipment", "summary") == 0
    assert json_rows(capsys)[0]["assets"] == 1


def test_equipment_cli_loans(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(db, *ADD) == 0
    assert add_person_cli(db, name="Kim Keeper", email="kim@example.org", role="keeper") == 0
    capsys.readouterr()
    assert (
        run_cli_json(
            db,
            "equipment",
            "checkout",
            "incubator-one",
            "--actor",
            "ada",
            "--person",
            "kim-keeper",
            "--on",
            "2026-05-01",
            "--due-on",
            "2026-05-08",
        )
        == 0
    )
    loan_id = json_out(capsys)["id"]
    assert run_cli_json(db, "equipment", "overdue-loans", "--as-of", "2026-05-09") == 1
    assert [row["id"] for row in json_rows(capsys)] == [loan_id]
    assert (
        run_cli(db, "equipment", "return", str(loan_id), "--actor", "ada", "--on", "2026-05-09")
        == 0
    )
    capsys.readouterr()
    assert run_cli_json(db, "equipment", "loans", "--person", "kim-keeper") == 0
    assert json_rows(capsys)[0]["returned_on"] == "2026-05-09"
    assert run_cli_json(db, "equipment", "due", "--as-of", "2026-06-02") == 1
    assert json_rows(capsys)[0]["due_state"] == "overdue"
