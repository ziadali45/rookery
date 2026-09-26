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
