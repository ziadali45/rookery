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
