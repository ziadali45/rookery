import json

import pytest

from helpers import add_person_cli, add_shift_cli, run_cli, run_cli_json


def test_shift_add_and_list_text_and_json(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert add_person_cli(db) == 0
    capsys.readouterr()
    assert add_shift_cli(db) == 0
    assert "scheduled shift 1 for vera-vet" in capsys.readouterr().out
    assert run_cli(db, "shift", "list", "--date", "2026-12-22") == 0
    assert "vera-vet" in capsys.readouterr().out
    assert run_cli_json(db, "shift", "list", "--person", "vera-vet") == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["rows"][0]["role"] == "vet"


def test_shift_list_empty_exits_one(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    assert run_cli(db, "shift", "list") == 1
    assert "no shifts yet" in capsys.readouterr().out


def test_shift_overlap_and_naive_timestamp_exit_codes(
    db: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert add_person_cli(db) == 0
    assert add_shift_cli(db) == 0
    capsys.readouterr()
    assert add_shift_cli(db) == 1
    assert "conflict" in capsys.readouterr().err
    assert (
        run_cli(
            db,
            "shift",
            "add",
            "--actor",
            "ada",
            "--person",
            "vera-vet",
            "--role",
            "vet",
            "--starts-at",
            "2026-12-23T08:00:00",
            "--ends-at",
            "2026-12-23T16:00:00",
        )
        == 2
    )
    assert "invalid_input" in capsys.readouterr().err


def test_shift_cancel_and_coverage_exit_codes(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    window = ("--starts-at", "2026-12-22T08:00:00+00:00", "--ends-at", "2026-12-22T16:00:00+00:00")
    capsys.readouterr()
    assert run_cli(db, "shift", "coverage", *window) == 1
    assert "understaffed: keeper, clinician, coordinator" in capsys.readouterr().out
    assert add_person_cli(db) == 0
    assert add_shift_cli(db) == 0
    capsys.readouterr()
    assert run_cli(db, "shift", "cancel", "1", "--actor", "ada", "--reason", "Sick") == 0
    assert "cancelled shift 1" in capsys.readouterr().out
    assert run_cli_json(db, "shift", "coverage", *window) == 1
    assert json.loads(capsys.readouterr().out)["clinicians"] == 0
