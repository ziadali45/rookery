import pytest

from helpers import json_out, json_rows, run_cli, run_cli_json


def test_donor_cli_round_trip(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(db, "donor", "list") == 1
    assert "no donors yet" in capsys.readouterr().out
    add = ("donor", "add", "--actor", "ada", "--name", "Moor Trust")
    assert run_cli(db, *add, "--email", "gifts@example.org") == 0
    assert "added donor moor-trust" in capsys.readouterr().out
    assert run_cli(db, *add) == 1
    assert "conflict" in capsys.readouterr().err
    assert run_cli_json(db, "donor", "list") == 0
    assert json_rows(capsys)[0]["slug"] == "moor-trust"


DONATE_ADD = (
    "donate",
    "add",
    "--actor",
    "ada",
    "--receipt",
    "rcpt-001",
    "--method",
    "transfer",
    "--on",
    "2026-12-20",
)


def test_donate_add_and_list_cli(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(db, "donor", "add", "--actor", "ada", "--name", "Moor Trust") == 0
    capsys.readouterr()
    assert run_cli(db, *DONATE_ADD, "--amount", "25.005") == 2
    assert "fractional cent" in capsys.readouterr().err
    assert run_cli_json(db, *DONATE_ADD, "--amount", "250.00", "--donor", "moor-trust") == 0
    payload = json_out(capsys)
    assert payload["amount_cents"] == 25000
    assert payload["status"] == "active"
    anonymous = (*DONATE_ADD[:5], "rcpt-002", *DONATE_ADD[6:])
    assert run_cli(db, *anonymous, "--amount", "5.00") == 0
    assert "from anonymous" in capsys.readouterr().out
    assert run_cli_json(db, "donate", "list", "--donor", "moor-trust") == 0
    assert [row["receipt_code"] for row in json_rows(capsys)] == ["rcpt-001"]


def test_donate_void_cli(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(db, *DONATE_ADD, "--amount", "10.00") == 0
    capsys.readouterr()
    void = (
        "donate",
        "void",
        "rcpt-001",
        "--actor",
        "ada",
        "--kind",
        "refund",
        "--reason",
        "donor asked",
        "--on",
        "2026-12-21",
    )
    assert run_cli(db, *void, "--amount", "11.00") == 1
    assert "exceeds remaining" in capsys.readouterr().err
    assert run_cli(db, *void, "--amount", "10.00") == 0
    assert "reversed: net 0.00" in capsys.readouterr().out


def test_donate_report_cli(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(db, "donate", "report") == 1
    assert "no donations in period" in capsys.readouterr().out
    assert run_cli(db, *DONATE_ADD, "--amount", "10.00", "--fund", "aviary") == 0
    capsys.readouterr()
    assert run_cli_json(db, "donate", "report", "--by", "fund") == 0
    rows = json_rows(capsys)
    assert [(row["group_key"], row["net_cents"]) for row in rows] == [("aviary", 1000)]
    assert run_cli(db, "donate", "report", "--from", "2027-01-01") == 1


def test_cost_add_and_list_cli(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(db, "cost", "list") == 1
    assert "no costs yet" in capsys.readouterr().out
    add = (
        "cost",
        "add",
        "--actor",
        "ada",
        "--category",
        "food",
        "--amount",
        "30.00",
        "--on",
        "2026-12-20",
    )
    assert run_cli(db, *add, "--patient", "ghost-001") == 1
    assert "not_found" in capsys.readouterr().err
    assert run_cli_json(db, *add) == 0
    assert json_out(capsys)["amount_cents"] == 3000
    assert run_cli_json(db, "cost", "list", "--category", "food") == 0
    assert json_rows(capsys)[0]["category"] == "food"


def test_cost_report_and_net_cli(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(db, *DONATE_ADD, "--amount", "100.00") == 0
    add = (
        "cost",
        "add",
        "--actor",
        "ada",
        "--category",
        "food",
        "--amount",
        "30.00",
        "--on",
        "2026-12-20",
    )
    assert run_cli(db, *add) == 0
    capsys.readouterr()
    assert run_cli_json(db, "cost", "report", "--by", "category") == 0
    assert [(row["group_key"], row["total_cents"]) for row in json_rows(capsys)] == [("food", 3000)]
    assert run_cli(db, "cost", "report", "--by", "net") == 0
    assert "net 70.00" in capsys.readouterr().out
