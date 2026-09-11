"""Reporting CLI: packs."""

from helpers_cli import json_rows, run_cli, run_cli_json


def _add_pack(db: str) -> None:
    assert (
        run_cli(
            db,
            "reporting",
            "pack-add",
            "--actor",
            "ada",
            "--name",
            "Annual Report 2026",
            "--kind",
            "annual",
            "--period-start",
            "2026-01-01",
            "--period-end",
            "2026-12-31",
            "--due-on",
            "2027-03-31",
        )
        == 0
    )


def test_pack_cli_round_trip(db: str, capsys: object) -> None:
    _add_pack(db)
    capsys.readouterr()  # type: ignore[attr-defined]
    assert run_cli_json(db, "reporting", "pack-list") == 0
    rows = json_rows(capsys)  # type: ignore[arg-type]
    assert rows[0]["slug"] == "annual-report-2026" and rows[0]["status"] == "draft"
    assert (
        run_cli(
            db,
            "reporting",
            "pack-status",
            "annual-report-2026",
            "--actor",
            "ada",
            "--to",
            "in-review",
        )
        == 0
    )


def test_section_cli(db: str) -> None:
    _add_pack(db)
    assert (
        run_cli(
            db,
            "reporting",
            "section-add",
            "--actor",
            "ada",
            "--pack",
            "annual-report-2026",
            "--title",
            "Outcomes",
            "--owner",
            "bea",
            "--position",
            "1",
        )
        == 0
    )
    assert run_cli(db, "reporting", "section-list", "--pack", "annual-report-2026") == 0
    assert (
        run_cli(
            db,
            "reporting",
            "section-advance",
            "1",
            "--actor",
            "bea",
            "--to",
            "drafted",
            "--word-count",
            "250",
        )
        == 0
    )


def test_figure_cli(db: str) -> None:
    _add_pack(db)
    assert (
        run_cli(
            db,
            "reporting",
            "figure-add",
            "--actor",
            "ada",
            "--pack",
            "annual-report-2026",
            "--label",
            "released",
            "--value",
            "128",
            "--unit",
            "count",
            "--source",
            "register",
        )
        == 0
    )
    assert run_cli(db, "reporting", "figure-list") == 0
    assert (
        run_cli(db, "reporting", "figure-verify", "1", "--actor", "bea", "--on", "2027-01-10") == 0
    )


def test_decide_publish_distribute_cli(db: str) -> None:
    _add_pack(db)
    slug = "annual-report-2026"
    assert run_cli(db, "reporting", "pack-status", slug, "--actor", "ada", "--to", "in-review") == 0
    assert (
        run_cli(
            db,
            "reporting",
            "pack-decide",
            slug,
            "--actor",
            "bea",
            "--decision",
            "approved",
            "--on",
            "2027-02-01",
        )
        == 0
    )
    assert run_cli(db, "reporting", "approval-list") == 0
    assert run_cli(db, "reporting", "pack-publish", slug, "--actor", "ada") == 0
    assert (
        run_cli(
            db,
            "reporting",
            "distribute",
            "--actor",
            "ada",
            "--pack",
            slug,
            "--channel",
            "website",
            "--recipient",
            "public",
            "--on",
            "2027-03-01",
        )
        == 0
    )
    assert run_cli(db, "reporting", "distribution-list") == 0


def test_reporting_reports_cli(db: str) -> None:
    _add_pack(db)
    assert run_cli(db, "reporting", "readiness") == 0
    assert run_cli(db, "reporting", "overdue", "--as-of", "2027-04-01") == 1
    assert run_cli(db, "reporting", "summary", "--as-of", "2027-04-01") == 0
    assert run_cli(db, "reporting", "timeline", "annual-report-2026") == 1
    assert run_cli(db, "reporting", "by-kind") == 0
    assert run_cli(db, "reporting", "section-load") == 1
    assert run_cli(db, "reporting", "figures") == 1
