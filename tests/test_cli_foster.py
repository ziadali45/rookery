"""Foster CLI: carer lifecycle, placement flow, and reports."""

from __future__ import annotations

from pathlib import Path

import pytest

from helpers import json_out, json_rows, make_in_care_patient, run_cli, run_cli_json
from rookery.store import Store


def seed_patient(db: str) -> None:
    store = Store(Path(db))
    try:
        make_in_care_patient(store)
    finally:
        store.close()


def test_foster_cli_flow(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    seed_patient(db)
    assert run_cli(db, "foster", "carer-list") == 1
    capsys.readouterr()
    assert (
        run_cli_json(
            db, "foster", "carer-add", "--actor", "ada", "--name", "Mina Hart", "--capacity", "2"
        )
        == 0
    )
    assert json_out(capsys)["slug"] == "mina-hart"
    assert (
        run_cli_json(
            db,
            "foster",
            "home-check",
            "mina-hart",
            "--actor",
            "ada",
            "--outcome",
            "passed",
            "--checked-on",
            "2026-12-01",
            "--expires-on",
            "2027-06-01",
        )
        == 0
    )
    capsys.readouterr()
    assert (
        run_cli_json(
            db,
            "foster",
            "place",
            "--actor",
            "ada",
            "--patient",
            "kite-001",
            "--carer",
            "mina-hart",
            "--starts-on",
            "2026-12-28",
            "--allowance",
            "4.50",
        )
        == 0
    )
    placement = json_out(capsys)
    assert placement["allowance_cents_per_day"] == 450
    assert run_cli_json(db, "foster", "overdue", "--as-of", "2027-01-13") == 0
    assert json_rows(capsys)[0]["days_overdue"] == 2
    assert run_cli_json(db, "foster", "allowance", "--as-of", "2026-12-30") == 0
    assert json_rows(capsys)[0]["allowance_cents"] == 1350
    assert (
        run_cli_json(
            db, "foster", "checkin", str(placement["id"]), "--actor", "ada", "--on", "2027-01-13"
        )
        == 0
    )
    capsys.readouterr()
    assert run_cli(db, "foster", "overdue", "--as-of", "2027-01-20") == 1
