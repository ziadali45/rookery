import pytest

from helpers_cli import json_out, run_cli, run_cli_json
from test_cli_habitat import _add_zone
from test_cli_partnerships import _add_partner


def test_habitat_summary_json_shape(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    _add_zone(db)
    capsys.readouterr()
    assert run_cli_json(db, "habitat", "summary", "--as-of", "2026-07-15") == 0
    payload = json_out(capsys)
    assert payload["zones"] == 1
    assert payload["wet_zones_alerting"] == 1
    assert payload["captures"] == 0
    assert set(payload) == {
        "zones",
        "active_zones",
        "total_area_sqm",
        "wet_zones_alerting",
        "tree_surveys_overdue",
        "invasive_follow_ups_overdue",
        "traps_deployed",
        "traps_low_battery",
        "captures",
    }


def test_partner_summary_json_shape(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    _add_partner(db)
    capsys.readouterr()
    assert run_cli_json(db, "partners", "summary", "--as-of", "2026-07-15") == 0
    payload = json_out(capsys)
    assert payload["partners"] == 1
    assert payload["active_partners"] == 1
    assert payload["current_mous"] == 0
    assert run_cli(db, "partners", "summary", "--as-of", "not-a-date") == 2
