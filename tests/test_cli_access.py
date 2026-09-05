"""Accessibility CLI: profiles."""

from helpers_cli import run_cli


def _add_profile(db: str) -> None:
    assert (
        run_cli(
            db,
            "access",
            "profile-add",
            "--actor",
            "ada",
            "--name",
            "Sam Rivers",
            "--format",
            "large-print",
            "--contact",
            "post",
            "--font-points",
            "18",
        )
        == 0
    )


def test_profile_cli(db: str) -> None:
    _add_profile(db)
    assert run_cli(db, "access", "profile-list") == 0
    assert run_cli(db, "access", "profile-show", "sam-rivers") == 0
    assert (
        run_cli(db, "access", "profile-status", "sam-rivers", "--actor", "ada", "--to", "inactive")
        == 0
    )


def test_request_cli(db: str) -> None:
    _add_profile(db)
    assert (
        run_cli(
            db,
            "access",
            "request-add",
            "--actor",
            "ada",
            "--profile",
            "sam-rivers",
            "--document",
            "Annual report",
            "--on",
            "2027-03-01",
            "--due-on",
            "2027-03-15",
        )
        == 0
    )
    assert (
        run_cli(db, "access", "request-status", "1", "--actor", "ada", "--to", "in-progress") == 0
    )
    assert run_cli(db, "access", "request-list") == 0
    assert run_cli(db, "access", "summary", "--as-of", "2027-03-01") == 0
    assert run_cli(db, "access", "by-format") == 0
    assert run_cli(db, "access", "requests") == 0
    assert run_cli(db, "access", "overdue", "--as-of", "2027-03-20") == 1
