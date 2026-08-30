import pytest

from helpers import add_grant_cli, json_out, json_rows, run_cli, run_cli_json

SLUG = "river-trust-aviary-roof"


def test_grant_spend_commands(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert add_grant_cli(db, "--starts-on", "2026-01-01", "--ends-on", "2026-12-31") == 0
    run_cli(db, "grant", "status", SLUG, "--actor", "ada", "--to", "awarded")
    run_cli(
        db,
        "cost",
        "add",
        "--actor",
        "ada",
        "--category",
        "facilities",
        "--amount",
        "1200.00",
        "--on",
        "2026-12-01",
    )
    capsys.readouterr()
    assert run_cli_json(db, "grant", "link-cost", SLUG, "--actor", "ada", "--cost-id", "1") == 0
    assert json_out(capsys)["remaining_cents"] == 380000
    assert run_cli_json(db, "grant", "spend", SLUG) == 0
    assert json_rows(capsys)[0]["amount_cents"] == 120000
    assert run_cli(db, "grant", "unlink-cost", SLUG, "--actor", "ada", "--cost-id", "1") == 0
    assert run_cli(db, "grant", "spend", SLUG) == 1
