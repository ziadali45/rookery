"""Retention CLI: policies and holds."""

from helpers_cli import run_cli


def _add_policy(db: str) -> None:
    assert (
        run_cli(
            db,
            "retention",
            "policy-add",
            "--actor",
            "ada",
            "--name",
            "Clinical archive",
            "--record-class",
            "clinical",
            "--action",
            "archive",
            "--retain-days",
            "2555",
        )
        == 0
    )


def test_policy_and_hold_cli(db: str) -> None:
    _add_policy(db)
    assert run_cli(db, "retention", "policy-list") == 0
    assert run_cli(db, "retention", "policy-show", "clinical-archive") == 0
    assert (
        run_cli(
            db,
            "retention",
            "hold-place",
            "--actor",
            "ada",
            "--policy",
            "clinical-archive",
            "--reason",
            "audit",
            "--on",
            "2027-01-05",
        )
        == 0
    )
    assert run_cli(db, "retention", "hold-list") == 0
    assert (
        run_cli(db, "retention", "hold-release", "1", "--actor", "bea", "--on", "2027-02-01") == 0
    )
    assert run_cli(db, "retention", "policy-retire", "clinical-archive", "--actor", "ada") == 0


def test_run_item_dispose_cli(db: str) -> None:
    assert (
        run_cli(
            db,
            "retention",
            "policy-add",
            "--actor",
            "ada",
            "--name",
            "Finance disposal",
            "--record-class",
            "finance",
            "--action",
            "dispose",
            "--retain-days",
            "365",
        )
        == 0
    )
    assert (
        run_cli(
            db,
            "retention",
            "run-plan",
            "--actor",
            "ada",
            "--policy",
            "finance-disposal",
            "--on",
            "2027-02-01",
            "--items-planned",
            "2",
        )
        == 0
    )
    assert (
        run_cli(
            db,
            "retention",
            "item-add",
            "--actor",
            "ada",
            "--run",
            "1",
            "--record-ref",
            "ledger-2020",
            "--recorded-on",
            "2020-01-01",
        )
        == 0
    )
    assert run_cli(db, "retention", "item-outcome", "1", "--actor", "ada", "--outcome", "kept") == 0
    assert run_cli(db, "retention", "item-list", "--run", "1") == 0
    assert run_cli(db, "retention", "run-status", "1", "--actor", "ada", "--to", "running") == 0
    assert run_cli(db, "retention", "run-list") == 0
    assert (
        run_cli(
            db,
            "retention",
            "dispose",
            "--actor",
            "ada",
            "--policy",
            "finance-disposal",
            "--method",
            "shred",
            "--on",
            "2027-03-01",
            "--items-count",
            "2",
            "--witness",
            "bea",
            "--certificate",
            "CERT-1",
        )
        == 0
    )
    assert run_cli(db, "retention", "disposal-list") == 0
    assert run_cli(db, "retention", "summary") == 0
    assert run_cli(db, "retention", "by-class") == 0
    assert run_cli(db, "retention", "runs") == 0
