import json

import pytest

from helpers import add_stock_item_cli, receive_batch_cli, run_cli, run_cli_json


def test_stock_item_and_batch_round_trip(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    assert add_stock_item_cli(db, "--reorder-threshold-milli", "2000") == 0
    assert "added stock item meloxicam" in capsys.readouterr().out
    assert receive_batch_cli(db) == 0
    assert "received lot lot-a of meloxicam: 10000" in capsys.readouterr().out
    assert run_cli(db, "stock", "item", "list") == 0
    assert "meloxicam" in capsys.readouterr().out
    assert run_cli_json(db, "stock", "batch", "list") == 0
    rows = json.loads(capsys.readouterr().out)["rows"]
    assert rows[0]["balance_milli"] == 10_000
    assert rows[0]["expiry_on"] == "2027-06-01"


def test_stock_empty_lists_exit_one(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    capsys.readouterr()
    assert run_cli(db, "stock", "item", "list") == 1
    assert "no stock items yet" in capsys.readouterr().out
    assert run_cli(db, "stock", "batch", "list") == 1
    assert "no stock batches yet" in capsys.readouterr().out


def test_stock_conflict_and_bad_date_exit_codes(
    db: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert add_stock_item_cli(db) == 0
    capsys.readouterr()
    assert add_stock_item_cli(db) == 1
    assert "conflict" in capsys.readouterr().err
    assert receive_batch_cli(db, "--expiry-on", "not-a-date") == 2
    assert "invalid_input" in capsys.readouterr().err


def test_stock_issue_waste_adjust_movements(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert add_stock_item_cli(db) == 0
    assert receive_batch_cli(db) == 0
    capsys.readouterr()
    issue = [
        "stock",
        "issue",
        "--actor",
        "ada",
        "--item",
        "meloxicam",
        "--quantity-milli",
        "2500",
        "--on",
        "2026-12-10",
    ]
    assert run_cli(db, *issue) == 0
    assert "issued 2500 milli-units of meloxicam (lot-a:2500)" in capsys.readouterr().out
    waste = [
        "stock",
        "waste",
        "1",
        "--actor",
        "ada",
        "--quantity-milli",
        "500",
        "--reason",
        "spoiled",
        "--on",
        "2026-12-10",
    ]
    assert run_cli(db, *waste) == 0
    assert "waste -500 milli-units on lot lot-a" in capsys.readouterr().out
    adjust = [
        "stock",
        "adjust",
        "1",
        "--actor",
        "ada",
        "--delta-milli",
        "-100",
        "--reason",
        "count",
        "--on",
        "2026-12-10",
    ]
    assert run_cli_json(db, *adjust) == 0
    assert json.loads(capsys.readouterr().out)["delta_milli"] == -100
    assert run_cli(db, "stock", "movements", "--kind", "issue") == 0
    assert "issue" in capsys.readouterr().out
    assert run_cli(db, "stock", "movements", "--item", "ghost") == 1


def test_stock_issue_insufficient_exits_one(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert add_stock_item_cli(db) == 0
    assert receive_batch_cli(db) == 0
    capsys.readouterr()
    too_much = [
        "stock",
        "issue",
        "--actor",
        "ada",
        "--item",
        "meloxicam",
        "--quantity-milli",
        "10001",
        "--on",
        "2026-12-10",
    ]
    assert run_cli(db, *too_much) == 1
    assert "insufficient unexpired stock" in capsys.readouterr().err


def test_stock_reports_cli(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(db, "stock", "balance", "--as-of", "2026-12-10") == 1
    assert run_cli(db, "stock", "expiry", "--as-of", "2026-12-10") == 0
    assert run_cli(db, "stock", "low", "--as-of", "2026-12-10") == 0
    assert run_cli(db, "stock", "value", "--as-of", "2026-12-10") == 1
    capsys.readouterr()
    assert add_stock_item_cli(db, "--reorder-threshold-milli", "20000") == 0
    assert receive_batch_cli(db) == 0
    capsys.readouterr()
    assert run_cli_json(db, "stock", "balance", "--as-of", "2026-12-10") == 0
    assert json.loads(capsys.readouterr().out)["rows"][0]["usable_milli"] == 10_000
    assert run_cli(db, "stock", "low", "--as-of", "2026-12-10") == 1
    assert "meloxicam" in capsys.readouterr().out
    assert run_cli(db, "stock", "expiry", "--as-of", "2027-05-20") == 1
    assert "lot-a" in capsys.readouterr().out
    assert run_cli(db, "stock", "value", "--as-of", "2026-12-10") == 0
    assert "usable 2500 cents" in capsys.readouterr().out
