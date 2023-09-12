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
