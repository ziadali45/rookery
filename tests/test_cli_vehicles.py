import pytest

from helpers import add_person_cli, json_out, json_rows, run_cli, run_cli_json

ADD = (
    "vehicle",
    "add",
    "--actor",
    "ada",
    "--name",
    "Rescue Van",
    "--registration",
    "AB12 CDE",
    "--kind",
    "van",
    "--acquired-on",
    "2025-01-10",
    "--service-due-on",
    "2026-06-01",
    "--mot-due-on",
    "2026-07-01",
    "--insurance-due-on",
    "2026-08-01",
    "--odometer-km",
    "42000",
)


def test_vehicle_cli_lifecycle(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli_json(db, *ADD) == 0
    assert json_out(capsys)["slug"] == "rescue-van"
    assert run_cli_json(db, "vehicle", "list", "--kind", "van") == 0
    assert [row["slug"] for row in json_rows(capsys)] == ["rescue-van"]
    assert run_cli_json(db, "vehicle", "show", "rescue-van") == 0
    assert json_out(capsys)["status"] == "active"
    assert (
        run_cli(
            db,
            "vehicle",
            "service",
            "rescue-van",
            "--actor",
            "ada",
            "--kind",
            "mot",
            "--on",
            "2026-06-20",
            "--next-due-on",
            "2027-06-20",
            "--cost-cents",
            "5500",
        )
        == 0
    )
    capsys.readouterr()
    assert run_cli_json(db, "vehicle", "services", "rescue-van") == 0
    assert [row["kind"] for row in json_rows(capsys)] == ["mot"]


def test_vehicle_cli_fuel_due_and_costs(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(db, *ADD) == 0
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
    capsys.readouterr()
    assert (
        run_cli_json(
            db,
            "vehicle",
            "fuel",
            "rescue-van",
            "--actor",
            "ada",
            "--person",
            "kim-keeper",
            "--on",
            "2026-05-01",
            "--milli-litres",
            "40500",
            "--cost-cents",
            "6075",
            "--odometer-km",
            "42500",
        )
        == 0
    )
    assert json_out(capsys)["milli_litres"] == 40500
    assert run_cli_json(db, "vehicle", "fuel-list", "rescue-van") == 0
    assert len(json_rows(capsys)) == 1
    assert run_cli_json(db, "vehicle", "timeline", "rescue-van") == 0
    assert [row["kind"] for row in json_rows(capsys)] == ["fuel"]
    assert run_cli_json(db, "vehicle", "due", "--as-of", "2026-06-02") == 1
    assert json_rows(capsys)[0]["due_state"] == "overdue"
    assert run_cli_json(db, "vehicle", "drivers", "--as-of", "2028-05-15") == 0
    assert json_rows(capsys)[0]["state"] == "due-soon"
    assert run_cli_json(db, "vehicle", "costs") == 0
    assert json_rows(capsys)[0]["fuel_cents"] == 6075
    assert (
        run_cli_json(
            db,
            "vehicle",
            "book",
            "rescue-van",
            "--actor",
            "ada",
            "--code",
            "book-001",
            "--person",
            "kim-keeper",
            "--starts-at",
            "2026-06-01T09:00:00+00:00",
            "--ends-at",
            "2026-06-01T12:00:00+00:00",
            "--purpose",
            "release trip",
        )
        == 0
    )
    assert json_out(capsys)["code"] == "book-001"
    assert run_cli_json(db, "vehicle", "bookings", "--vehicle", "rescue-van") == 0
    assert len(json_rows(capsys)) == 1
    assert (
        run_cli(
            db,
            "vehicle",
            "booking-cancel",
            "book-001",
            "--actor",
            "ada",
            "--reason",
            "postponed",
        )
        == 0
    )
    capsys.readouterr()
    assert (
        run_cli_json(
            db,
            "vehicle",
            "defect",
            "rescue-van",
            "--actor",
            "ada",
            "--person",
            "kim-keeper",
            "--on",
            "2026-06-02",
            "--severity",
            "minor",
            "--description",
            "mirror loose",
        )
        == 0
    )
    defect_id = json_out(capsys)["id"]
    assert run_cli_json(db, "vehicle", "defects", "--status", "open") == 0
    assert len(json_rows(capsys)) == 1
    assert (
        run_cli(db, "vehicle", "defect-fix", str(defect_id), "--actor", "ada", "--on", "2026-06-03")
        == 0
    )
    capsys.readouterr()
    assert (
        run_cli(db, "vehicle", "move", "rescue-van", "--actor", "ada", "--to", "maintenance") == 0
    )
