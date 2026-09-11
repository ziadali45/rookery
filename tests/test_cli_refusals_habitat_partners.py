import pytest

from helpers_cli import run_cli


def test_unknown_zone_and_partner_exit_one(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(db, "habitat", "zone-show", "no-such-zone") == 1
    assert run_cli(db, "habitat", "timeline", "no-such-zone") == 1
    assert run_cli(db, "traps", "show", "no-such-trap") == 1
    assert run_cli(db, "partners", "show", "no-such-partner") == 1
    assert run_cli(db, "partners", "timeline", "no-such-partner") == 1
    capsys.readouterr()


def test_empty_lists_exit_one(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(db, "habitat", "zone-list") == 1
    assert run_cli(db, "partners", "list") == 1
    assert run_cli(db, "partners", "mou-list") == 1
    assert run_cli(db, "traps", "list") == 1
    capsys.readouterr()
