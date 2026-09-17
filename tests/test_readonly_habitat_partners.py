import pytest

from helpers_cli import run_cli
from rookery.cli import main


def test_readonly_refuses_habitat_and_partner_writes(
    db: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run_cli(db, "habitat", "zone-list") in (0, 1)
    capsys.readouterr()
    assert (
        main(
            [
                "--db",
                db,
                "--readonly",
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
            ]
        )
        == 2
    )
    assert (
        main(
            [
                "--db",
                db,
                "--readonly",
                "partners",
                "add",
                "--actor",
                "ada",
                "--name",
                "Riverside Rescue",
                "--kind",
                "rescue-centre",
            ]
        )
        == 2
    )
    capsys.readouterr()
    assert main(["--db", db, "--readonly", "habitat", "summary"]) == 0
    assert main(["--db", db, "--readonly", "partners", "summary"]) == 0
