import pytest

from helpers import admit_patient_cli, json_out, json_rows, run_cli, run_cli_json
from test_cli_intake import REPORT


def test_admissions_outcomes_release_rate_cli(
    patient_db: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run_cli(patient_db, "report", "admissions") == 1
    capsys.readouterr()
    assert admit_patient_cli(patient_db) == 0
    capsys.readouterr()
    assert run_cli_json(patient_db, "report", "admissions", "--by", "cause") == 0
    rows = json_rows(capsys)
    assert rows[0]["group_key"] == "unknown"
    assert rows[0]["share_bp"] == 10000
    assert run_cli_json(patient_db, "report", "outcomes") == 0
    assert json_rows(capsys)[0]["group_key"] == "admitted"
    assert run_cli_json(patient_db, "report", "release-rate") == 0
    assert json_out(capsys)["release_rate_bp"] is None


def test_stay_and_mortality_cli(patient_db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert admit_patient_cli(patient_db) == 0
    assert (
        run_cli(
            patient_db,
            "patient",
            "transition",
            "kite-001",
            "--to",
            "deceased",
            "--actor",
            "ada",
        )
        == 0
    )
    capsys.readouterr()
    assert run_cli_json(patient_db, "report", "stay") == 0
    assert json_out(capsys)["patient_count"] == 1
    assert run_cli_json(patient_db, "report", "mortality") == 0
    rows = json_rows(capsys)
    assert rows[0]["species_slug"] == "red-kite"
    assert rows[0]["mortality_rate_bp"] == 10000


def test_utilisation_and_staff_hours_cli(
    patient_db: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert (
        run_cli_json(
            patient_db,
            "report",
            "utilisation",
            "--from",
            "2026-12-01",
            "--to",
            "2026-12-10",
        )
        == 0
    )
    assert json_out(capsys)["capacity_units"] == 8
    assert run_cli(patient_db, "report", "staff-hours") == 1


def test_cost_and_conversion_cli(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli_json(db, "report", "cost-per-day") == 0
    assert json_out(capsys)["cents_per_patient_day_milli"] is None
    assert run_cli_json(db, "report", "donation-conversion") == 0
    assert json_out(capsys)["conversion_bp"] is None


def test_grouped_reports_csv(patient_db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert admit_patient_cli(patient_db) == 0
    capsys.readouterr()
    assert run_cli(patient_db, "report", "admissions", "--csv") == 0
    assert capsys.readouterr().out == ("group_key,item_count,share_bp\nred-kite,1,10000\n")
    assert run_cli(patient_db, "report", "mortality", "--csv") == 1
    assert capsys.readouterr().out.startswith("species_slug,")


def test_intake_report_cli(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(db, *REPORT) == 0
    capsys.readouterr()
    assert run_cli_json(db, "report", "intake") == 0
    assert json_rows(capsys)[0]["group_key"] == "injured"
    assert run_cli_json(db, "report", "intake-conversion") == 0
    assert json_out(capsys)["open_count"] == 1


def test_transports_report_cli(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli_json(db, "report", "transports") == 0
    assert json_out(capsys)["transport_count"] == 0
