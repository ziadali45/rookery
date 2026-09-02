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
