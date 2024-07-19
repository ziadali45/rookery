"""Membership CLI: tier, join, renew, status end to end."""

from __future__ import annotations

import pytest

from helpers import json_out, json_rows, run_cli, run_cli_json


def test_member_cli_flow(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert (
        run_cli(
            db,
            "member",
            "tier-add",
            "--actor",
            "ada",
            "--name",
            "Friend",
            "--price-cents",
            "3000",
            "--duration-days",
            "365",
        )
        == 0
    )
    capsys.readouterr()
    assert (
        run_cli_json(
            db,
            "member",
            "join",
            "--actor",
            "ada",
            "--name",
            "Mina Member",
            "--email",
            "mina@example.org",
            "--tier",
            "friend",
            "--starts-on",
            "2026-12-22",
        )
        == 0
    )
    assert json_out(capsys)["member_slug"] == "mina-member"
    assert run_cli_json(db, "member", "status", "--as-of", "2026-12-22") == 0
    assert json_rows(capsys)[0]["status"] == "current"
    assert (
        run_cli_json(
            db,
            "member",
            "renew",
            "--actor",
            "ada",
            "--member",
            "mina-member",
            "--tier",
            "friend",
            "--starts-on",
            "2026-12-22",
        )
        == 0
    )
    assert json_out(capsys)["ends_on"] == "2028-12-22"
