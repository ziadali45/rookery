import pytest

from helpers_cli import json_out, json_rows, run_cli, run_cli_json


def _add_zone(db: str) -> None:
    assert (
        run_cli(
            db,
            "habitat",
            "zone-add",
            "--actor",
            "ada",
            "--name",
            "North Pond",
            "--kind",
            "pond",
            "--area-sqm",
            "2400",
        )
        == 0
    )


def test_zone_commands(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(db, "habitat", "zone-list") == 1
    capsys.readouterr()
    _add_zone(db)
    capsys.readouterr()
    assert run_cli_json(db, "habitat", "zone-list", "--kind", "pond") == 0
    assert json_rows(capsys)[0]["slug"] == "north-pond"
    assert run_cli_json(db, "habitat", "zone-show", "north-pond") == 0
    assert json_out(capsys)["area_sqm"] == 2400
    assert (
        run_cli(db, "habitat", "zone-status", "north-pond", "--actor", "ada", "--to", "resting")
        == 0
    )
    assert "resting" in capsys.readouterr().out
    assert run_cli_json(db, "habitat", "zone-list", "--status", "active") == 1


def test_water_commands(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    _add_zone(db)
    assert (
        run_cli(
            db,
            "people",
            "add",
            "--actor",
            "ada",
            "--name",
            "Vera Vet",
            "--email",
            "vera@example.org",
            "--role",
            "vet",
            "--joined-on",
            "2026-01-05",
        )
        == 0
    )
    capsys.readouterr()
    assert (
        run_cli(
            db,
            "habitat",
            "water-record",
            "--actor",
            "ada",
            "--zone",
            "north-pond",
            "--by",
            "vera-vet",
            "--on",
            "2026-06-01",
            "--ph-milli",
            "7200",
            "--oxygen-milli",
            "8200",
            "--ammonia-milli",
            "120",
            "--temperature-milli-c",
            "17400",
        )
        == 0
    )
    assert "pass" in capsys.readouterr().out
    assert run_cli_json(db, "habitat", "water-list", "--verdict", "pass") == 0
    assert json_rows(capsys)[0]["zone_slug"] == "north-pond"
    assert run_cli(db, "habitat", "water-alerts", "--as-of", "2026-06-20") == 0
    capsys.readouterr()
    assert run_cli(db, "habitat", "water-alerts", "--as-of", "2026-09-01") == 1


def test_tree_commands(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert (
        run_cli(
            db,
            "habitat",
            "zone-add",
            "--actor",
            "ada",
            "--name",
            "West Wood",
            "--kind",
            "woodland",
            "--area-sqm",
            "18000",
        )
        == 0
    )
    assert (
        run_cli(
            db,
            "people",
            "add",
            "--actor",
            "ada",
            "--name",
            "Vera Vet",
            "--email",
            "vera@example.org",
            "--role",
            "vet",
            "--joined-on",
            "2026-01-05",
        )
        == 0
    )
    capsys.readouterr()
    assert (
        run_cli(
            db,
            "habitat",
            "tree-record",
            "--actor",
            "ada",
            "--zone",
            "west-wood",
            "--by",
            "vera-vet",
            "--on",
            "2026-03-01",
            "--next-due-on",
            "2027-03-01",
            "--tree-count",
            "420",
            "--dead-count",
            "6",
            "--condition",
            "healthy",
        )
        == 0
    )
    assert "healthy" in capsys.readouterr().out
    assert run_cli_json(db, "habitat", "tree-list", "--zone", "west-wood") == 0
    assert json_rows(capsys)[0]["tree_count"] == 420
    assert run_cli(db, "habitat", "tree-due", "--as-of", "2027-04-01") == 1


def test_invasive_commands(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    _add_zone(db)
    capsys.readouterr()
    assert (
        run_cli(
            db,
            "habitat",
            "invasive-record",
            "--actor",
            "ada",
            "--zone",
            "north-pond",
            "--species",
            "Himalayan balsam",
            "--method",
            "pulling",
            "--on",
            "2026-06-01",
            "--follow-up-on",
            "2026-07-01",
            "--area-sqm",
            "300",
        )
        == 0
    )
    assert "open" in capsys.readouterr().out
    assert run_cli_json(db, "habitat", "invasive-list", "--status", "open") == 0
    assert json_rows(capsys)[0]["species_name"] == "Himalayan balsam"
    assert run_cli(db, "habitat", "invasive-overdue", "--as-of", "2026-07-15") == 1
    capsys.readouterr()
    assert (
        run_cli(
            db,
            "habitat",
            "invasive-status",
            "1",
            "--actor",
            "ada",
            "--to",
            "cleared",
            "--on",
            "2026-07-16",
        )
        == 0
    )
    capsys.readouterr()
    assert run_cli_json(db, "habitat", "invasive-load") == 0
    assert json_rows(capsys)[0]["cleared_cases"] == 1
    assert run_cli_json(db, "habitat", "timeline", "north-pond") == 0
    assert json_rows(capsys)[0]["kind"] == "invasive-treatment"
    assert run_cli(db, "habitat", "summary", "--as-of", "2026-07-15") == 0
    assert "zones 1/1" in capsys.readouterr().out
    assert run_cli_json(db, "habitat", "zone-area") == 0
    assert json_rows(capsys)[0]["area_sqm"] == 2400
    assert run_cli(db, "habitat", "water-counts") == 1
    capsys.readouterr()
    assert run_cli_json(db, "habitat", "zone-load") == 0
    assert json_rows(capsys)[0]["zone_slug"] == "north-pond"
    assert run_cli(db, "habitat", "tree-conditions") == 1


def test_tree_conditions_with_data(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    commands = [
        (
            "habitat",
            "zone-add",
            "--actor",
            "ada",
            "--name",
            "West Wood",
            "--kind",
            "woodland",
            "--area-sqm",
            "18000",
        ),
        (
            "people",
            "add",
            "--actor",
            "ada",
            "--name",
            "Vera Vet",
            "--email",
            "vera@example.org",
            "--role",
            "vet",
            "--joined-on",
            "2026-01-05",
        ),
        (
            "habitat",
            "tree-record",
            "--actor",
            "ada",
            "--zone",
            "west-wood",
            "--by",
            "vera-vet",
            "--on",
            "2026-03-01",
            "--next-due-on",
            "2027-03-01",
            "--tree-count",
            "420",
            "--dead-count",
            "6",
            "--condition",
            "healthy",
        ),
    ]
    for command in commands:
        assert run_cli(db, *command) == 0
    capsys.readouterr()
    assert run_cli_json(db, "habitat", "tree-conditions") == 0
    row = json_rows(capsys)[0]
    assert row["condition"] == "healthy"
    assert row["trees"] == 420 and row["dead_trees"] == 6
