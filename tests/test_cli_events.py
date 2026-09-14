"""Events CLI: add, book, check in."""

from __future__ import annotations

import pytest

from helpers import json_out, run_cli, run_cli_json


def test_event_cli_flow(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert (
        run_cli(
            db,
            "event",
            "add",
            "--actor",
            "ada",
            "--title",
            "Open Day",
            "--starts-at",
            "2027-01-10T10:00:00Z",
            "--capacity",
            "3",
        )
        == 0
    )
    capsys.readouterr()
    assert (
        run_cli_json(
            db,
            "event",
            "book",
            "--actor",
            "ada",
            "--event",
            "open-day",
            "--name",
            "Mina Guest",
            "--email",
            "mina@example.org",
            "--seats",
            "2",
        )
        == 0
    )
    booking = json_out(capsys)
    assert booking["status"] == "confirmed"
    assert run_cli_json(db, "event", "check-in", str(booking["id"]), "--actor", "ada") == 0
    assert json_out(capsys)["checked_in"] == 1
