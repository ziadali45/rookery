import pytest

from helpers import admit_patient_cli, json_out, json_rows, run_cli, run_cli_json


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
