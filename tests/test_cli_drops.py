"""File-drop CLI: channels."""

from helpers_cli import run_cli


def _add_channel(db: str) -> None:
    assert (
        run_cli(
            db,
            "drops",
            "channel-add",
            "--actor",
            "ada",
            "--name",
            "Lab inbox",
            "--kind",
            "lab-results",
            "--format",
            "csv",
            "--max-bytes",
            "1048576",
        )
        == 0
    )


def test_channel_cli(db: str) -> None:
    _add_channel(db)
    assert run_cli(db, "drops", "channel-list") == 0
    assert run_cli(db, "drops", "channel-show", "lab-inbox") == 0
    assert (
        run_cli(db, "drops", "channel-status", "lab-inbox", "--actor", "ada", "--to", "paused") == 0
    )


def test_file_cli(db: str) -> None:
    _add_channel(db)
    assert (
        run_cli(
            db,
            "drops",
            "receive",
            "--actor",
            "ada",
            "--channel",
            "lab-inbox",
            "--filename",
            "results.csv",
            "--byte-size",
            "90",
            "--checksum",
            "a1",
            "--on",
            "2027-01-05",
        )
        == 0
    )
    assert (
        run_cli(
            db,
            "drops",
            "file-status",
            "1",
            "--actor",
            "ada",
            "--to",
            "accepted",
            "--rows-total",
            "10",
            "--rows-accepted",
            "9",
        )
        == 0
    )
    assert run_cli(db, "drops", "file-list") == 0


def test_error_cli(db: str) -> None:
    _add_channel(db)
    assert (
        run_cli(
            db,
            "drops",
            "receive",
            "--actor",
            "ada",
            "--channel",
            "lab-inbox",
            "--filename",
            "results.csv",
            "--byte-size",
            "90",
            "--checksum",
            "a1",
            "--on",
            "2027-01-05",
        )
        == 0
    )
    assert (
        run_cli(
            db,
            "drops",
            "error-add",
            "--actor",
            "ada",
            "--file",
            "1",
            "--row",
            "3",
            "--code",
            "bad-date",
            "--message",
            "not ISO",
        )
        == 0
    )
    assert run_cli(db, "drops", "error-list", "--file", "1") == 1
    assert run_cli(db, "drops", "error-resolve", "1", "--actor", "bea") == 0
    assert run_cli(db, "drops", "error-list", "--file", "1", "--unresolved") == 0
    assert run_cli(db, "drops", "health") == 0
    assert run_cli(db, "drops", "summary") == 0
    assert run_cli(db, "drops", "by-kind") == 0
    assert run_cli(db, "drops", "files") == 0
