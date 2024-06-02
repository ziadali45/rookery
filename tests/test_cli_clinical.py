import pytest

from helpers import (
    add_exam_cli,
    add_person_cli,
    add_species_cli,
    admit_patient_cli,
    json_rows,
    run_cli,
    run_cli_json,
)


def add_glucose_cli(db: str) -> int:
    return run_cli(db, "lab", "type-add", "--actor", "ada", "--name", "Glucose", "--unit", "mmol/L")


def record_glucose_cli(db: str, value_milli: int = 12000) -> int:
    return run_cli(
        db,
        "lab",
        "record",
        "--actor",
        "ada",
        "--patient",
        "kite-001",
        "--test-type",
        "glucose",
        "--value-milli",
        str(value_milli),
        "--sampled-at",
        "2026-12-21T09:00:00Z",
        "--recorded-by",
        "vera-vet",
    )


def test_lab_type_commands(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(db, "lab", "type-list") == 1
    capsys.readouterr()
    assert add_glucose_cli(db) == 0
    assert "glucose" in capsys.readouterr().out
    assert run_cli_json(db, "lab", "type-list") == 0
    assert [row["slug"] for row in json_rows(capsys)] == ["glucose"]


def test_lab_range_commands(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert add_species_cli(db) == 0
    assert add_glucose_cli(db) == 0
    capsys.readouterr()
    assert (
        run_cli(
            db,
            "lab",
            "range-set",
            "--actor",
            "ada",
            "--test-type",
            "glucose",
            "--species",
            "red-kite",
            "--low-milli",
            "8000",
            "--high-milli",
            "16000",
        )
        == 0
    )
    assert "8000..16000" in capsys.readouterr().out
    assert run_cli_json(db, "lab", "range-list") == 0
    assert json_rows(capsys)[0]["species_slug"] == "red-kite"


def seed_lab_patient(db: str) -> None:
    assert add_species_cli(db) == 0
    assert add_person_cli(db) == 0
    assert admit_patient_cli(db, extra=("--admitted-at", "2026-12-20T09:00:00Z")) == 0
    assert add_glucose_cli(db) == 0


def test_lab_record_and_list(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    seed_lab_patient(db)
    capsys.readouterr()
    assert record_glucose_cli(db) == 0
    assert "(unknown)" in capsys.readouterr().out
    assert run_cli_json(db, "lab", "list", "kite-001") == 0
    assert json_rows(capsys)[0]["value_milli"] == 12000


def test_lab_abnormal_and_review(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    seed_lab_patient(db)
    assert (
        run_cli(
            db,
            "lab",
            "range-set",
            "--actor",
            "ada",
            "--test-type",
            "glucose",
            "--species",
            "red-kite",
            "--low-milli",
            "8000",
            "--high-milli",
            "16000",
        )
        == 0
    )
    assert record_glucose_cli(db, 20000) == 0
    capsys.readouterr()
    assert run_cli_json(db, "lab", "abnormal") == 0
    assert json_rows(capsys)[0]["flag"] == "high"
    assert run_cli(db, "lab", "review", "1", "--actor", "ada", "--reviewer", "vera-vet") == 0
    assert "reviewed by vera-vet" in capsys.readouterr().out
    assert run_cli(db, "lab", "abnormal") == 1


def test_prevention_rule_commands(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert add_species_cli(db) == 0
    capsys.readouterr()
    args = (
        "prevention",
        "rule-add",
        "--actor",
        "ada",
        "--species",
        "red-kite",
        "--kind",
        "deworming",
        "--product",
        "Fenbendazole",
        "--interval-days",
        "90",
    )
    assert run_cli(db, *args) == 0
    assert "every 90 days" in capsys.readouterr().out
    assert run_cli_json(db, "prevention", "rule-list") == 0
    assert json_rows(capsys)[0]["product_name"] == "Fenbendazole"


def test_prevention_administer_and_list(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    seed_lab_patient(db)
    capsys.readouterr()
    args = (
        "prevention",
        "administer",
        "--actor",
        "ada",
        "--patient",
        "kite-001",
        "--kind",
        "deworming",
        "--product",
        "Fenbendazole",
        "--on",
        "2026-12-21",
        "--by",
        "vera-vet",
    )
    assert run_cli(db, *args) == 0
    assert "dose 1" in capsys.readouterr().out
    assert run_cli_json(db, "prevention", "list", "kite-001") == 0
    assert json_rows(capsys)[0]["kind"] == "deworming"


def test_prevention_due_command(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    seed_lab_patient(db)
    args = (
        "prevention",
        "rule-add",
        "--actor",
        "ada",
        "--species",
        "red-kite",
        "--kind",
        "deworming",
        "--product",
        "Fenbendazole",
        "--interval-days",
        "30",
    )
    assert run_cli(db, *args) == 0
    capsys.readouterr()
    assert run_cli(db, "prevention", "due", "--as-of", "2027-01-10") == 1
    capsys.readouterr()
    assert run_cli_json(db, "prevention", "due", "--as-of", "2027-02-01") == 0
    assert json_rows(capsys)[0]["status"] == "overdue"


def test_behaviour_record_and_list(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    seed_lab_patient(db)
    capsys.readouterr()
    args = (
        "behaviour",
        "record",
        "--actor",
        "ada",
        "--patient",
        "kite-001",
        "--observer",
        "vera-vet",
        "--observed-at",
        "2026-12-21T09:00:00Z",
        "--duration-minutes",
        "30",
        "--code",
        "feeding",
    )
    assert run_cli(db, *args) == 0
    assert "feeding (+3)" in capsys.readouterr().out
    assert run_cli_json(db, "behaviour", "list", "kite-001") == 0
    assert json_rows(capsys)[0]["welfare_points"] == 3
    assert run_cli(db, "behaviour", "welfare", "kite-001") == 0
    assert "welfare good" in capsys.readouterr().out
    assert run_cli_json(db, "behaviour", "codes") == 0
    assert {row["code"] for row in json_rows(capsys)} >= {"feeding", "pacing"}


def test_timeline_command(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    seed_lab_patient(db)
    capsys.readouterr()
    assert run_cli(db, "timeline", "show", "kite-001") == 1
    capsys.readouterr()
    assert add_exam_cli(db) == 0
    capsys.readouterr()
    assert run_cli_json(db, "timeline", "show", "kite-001", "--kind", "examination") == 0
    assert json_rows(capsys)[0]["summary"] == "fair"
