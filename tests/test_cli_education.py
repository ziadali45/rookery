"""Education CLI through the real entry point."""

from __future__ import annotations

from pathlib import Path

import pytest

from helpers_cli import json_rows, run_cli, run_cli_json
from helpers_education import education_store
from rookery.store import Store


def seed(db: str) -> None:
    store = education_store(Store(Path(db)))
    store.close()


def test_visit_book_and_list(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    seed(db)
    assert run_cli(db, "education", "visits") == 1
    capsys.readouterr()
    assert (
        run_cli(
            db,
            "education",
            "visit-book",
            "--actor",
            "ada",
            "--school",
            "Riverside Primary",
            "--on",
            "2027-01-15",
            "--guide",
            "gina-guide",
            "--children",
            "30",
            "--adults",
            "3",
            "--fee-cents",
            "15000",
        )
        == 0
    )
    assert "visit 1" in capsys.readouterr().out
    assert run_cli_json(db, "education", "visits") == 0
    assert json_rows(capsys)[0]["children"] == 30
    assert run_cli(db, "education", "visit-status", "1", "--actor", "ada", "--to", "confirmed") == 0
    assert "confirmed" in capsys.readouterr().out


def test_talk_cli(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    seed(db)
    assert (
        run_cli(
            db,
            "education",
            "talk-schedule",
            "--actor",
            "ada",
            "--title",
            "Kites",
            "--speaker",
            "gina-guide",
            "--on",
            "2027-01-15",
            "--topic",
            "species",
            "--audience",
            "40",
        )
        == 0
    )
    assert "talk 1" in capsys.readouterr().out
    assert run_cli_json(db, "education", "talks") == 0
    assert json_rows(capsys)[0]["topic"] == "species"
    assert run_cli(db, "education", "income") == 0
    assert "total_cents=0" in capsys.readouterr().out
    assert run_cli(db, "education", "feedback-summary") == 0
    assert "responses=0" in capsys.readouterr().out
    assert run_cli(db, "education", "upcoming", "--as-of", "2027-01-10") == 1
    capsys.readouterr()
    assert run_cli_json(db, "education", "guides-available", "--on", "2027-01-16") == 0
    assert json_rows(capsys)[0]["guide_slug"] == "gina-guide"
