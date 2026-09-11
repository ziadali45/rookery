import pytest

from helpers_cli import json_rows, run_cli, run_cli_json


def _add_partner(db: str) -> None:
    assert (
        run_cli(
            db,
            "partners",
            "add",
            "--actor",
            "ada",
            "--name",
            "Riverside Rescue",
            "--kind",
            "rescue-centre",
            "--contact-email",
            "sam@riverside.example.org",
        )
        == 0
    )


def test_partner_commands(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    _add_partner(db)
    assert "riverside-rescue" in capsys.readouterr().out
    assert run_cli_json(db, "partners", "list", "--status", "active") == 0
    assert json_rows(capsys)[0]["kind"] == "rescue-centre"
    assert run_cli(db, "partners", "show", "riverside-rescue") == 0
    capsys.readouterr()
    assert (
        run_cli(db, "partners", "status", "riverside-rescue", "--actor", "ada", "--to", "paused")
        == 0
    )
    assert "paused" in capsys.readouterr().out


def test_mou_commands(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    _add_partner(db)
    capsys.readouterr()
    assert (
        run_cli(
            db,
            "partners",
            "mou-add",
            "--actor",
            "ada",
            "--partner",
            "riverside-rescue",
            "--title",
            "Overflow housing agreement",
            "--starts-on",
            "2026-01-01",
            "--ends-on",
            "2026-12-31",
        )
        == 0
    )
    assert "MOU 1" in capsys.readouterr().out
    assert run_cli_json(db, "partners", "mou-list", "--partner", "riverside-rescue") == 0
    assert json_rows(capsys)[0]["ends_on"] == "2026-12-31"
    assert run_cli(db, "partners", "mou-expiring", "--as-of", "2027-01-15") == 1
    capsys.readouterr()
    assert (
        run_cli(db, "partners", "mou-renew", "1", "--actor", "ada", "--ends-on", "2027-12-31") == 0
    )
    capsys.readouterr()
    assert (
        run_cli(
            db,
            "partners",
            "mou-terminate",
            "1",
            "--actor",
            "ada",
            "--on",
            "2027-06-01",
            "--reason",
            "Partner withdrew",
        )
        == 0
    )


def test_referral_commands(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    _add_partner(db)
    assert (
        run_cli(
            db,
            "species",
            "add",
            "--actor",
            "ada",
            "--name",
            "Red kite",
            "--diet-class",
            "carnivore",
            "--habitat",
            "aviary",
            "--size-class",
            "large",
        )
        == 0
    )
    capsys.readouterr()
    assert (
        run_cli(
            db,
            "partners",
            "referral-add",
            "--actor",
            "ada",
            "--partner",
            "riverside-rescue",
            "--direction",
            "out",
            "--reason",
            "Specialist flight assessment",
            "--on",
            "2026-06-01",
            "--species",
            "red-kite",
        )
        == 0
    )
    assert "pending" in capsys.readouterr().out
    assert run_cli_json(db, "partners", "referral-list", "--direction", "out") == 0
    assert json_rows(capsys)[0]["status"] == "pending"
    assert run_cli(db, "partners", "referral-stale", "--as-of", "2026-06-20") == 1
    capsys.readouterr()
    assert (
        run_cli(
            db,
            "partners",
            "referral-status",
            "1",
            "--actor",
            "ada",
            "--to",
            "accepted",
            "--on",
            "2026-06-21",
        )
        == 0
    )
    capsys.readouterr()
    assert run_cli_json(db, "partners", "referral-flow") == 0
    assert json_rows(capsys)[0]["referrals"] == 1
    assert run_cli_json(db, "partners", "referral-acceptance") == 0
    assert json_rows(capsys)[0]["acceptance_bp"] == 10000


def test_protocol_commands(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    _add_partner(db)
    capsys.readouterr()
    assert (
        run_cli(
            db,
            "partners",
            "protocol-add",
            "--actor",
            "ada",
            "--partner",
            "riverside-rescue",
            "--title",
            "Transfer handling protocol",
            "--agreed-on",
            "2026-01-15",
            "--review-due-on",
            "2027-01-15",
        )
        == 0
    )
    assert "v1" in capsys.readouterr().out
    assert run_cli_json(db, "partners", "protocol-list", "--status", "current") == 0
    assert json_rows(capsys)[0]["version"] == 1
    assert run_cli(db, "partners", "protocol-review", "--as-of", "2027-02-01") == 1
    capsys.readouterr()
    assert run_cli(db, "partners", "protocol-withdraw", "1", "--actor", "ada") == 0
    capsys.readouterr()
    assert run_cli_json(db, "partners", "timeline", "riverside-rescue") == 0
    assert json_rows(capsys)[0]["kind"] == "protocol"
    assert run_cli(db, "partners", "summary", "--as-of", "2026-07-01") == 0
    assert "partners 1/1" in capsys.readouterr().out
    assert run_cli_json(db, "partners", "by-kind") == 0
    assert json_rows(capsys)[0]["kind"] == "rescue-centre"
    assert run_cli_json(db, "partners", "load") == 0
    assert json_rows(capsys)[0]["partner_slug"] == "riverside-rescue"
