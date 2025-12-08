import pytest

from helpers import add_person_cli, json_out, json_rows, run_cli, run_cli_json


def seed_person(db: str) -> None:
    assert add_person_cli(db, name="Kim Keeper", email="kim@example.org", role="keeper") == 0


def test_safety_cli_risk(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    seed_person(db)
    capsys.readouterr()
    assert (
        run_cli_json(
            db,
            "safety",
            "risk-add",
            "--actor",
            "ada",
            "--title",
            "Raptor Handling",
            "--area",
            "aviary",
            "--assessor",
            "kim-keeper",
            "--assessed-on",
            "2026-01-15",
            "--review-due-on",
            "2026-07-15",
            "--likelihood",
            "3",
            "--severity",
            "4",
        )
        == 0
    )
    assert json_out(capsys)["slug"] == "raptor-handling"
    assert run_cli_json(db, "safety", "risk-list") == 0
    assert len(json_rows(capsys)) == 1
    assert run_cli_json(db, "safety", "risk-due", "--as-of", "2026-07-16") == 1
    assert json_rows(capsys)[0]["review_state"] == "overdue"
    assert (
        run_cli(
            db,
            "safety",
            "risk-review",
            "raptor-handling",
            "--actor",
            "ada",
            "--reviewer",
            "kim-keeper",
            "--on",
            "2026-07-16",
            "--next-review-due-on",
            "2027-01-16",
            "--likelihood",
            "2",
            "--severity",
            "4",
        )
        == 0
    )
    capsys.readouterr()
    assert run_cli_json(db, "safety", "risk-reviews", "raptor-handling") == 0
    assert len(json_rows(capsys)) == 1
    assert run_cli_json(db, "safety", "risk-timeline", "raptor-handling") == 0
    assert json_rows(capsys)[0]["kind"] == "assessed"
    assert (
        run_cli_json(
            db,
            "safety",
            "risk-action-add",
            "raptor-handling",
            "--actor",
            "ada",
            "--owner",
            "kim-keeper",
            "--title",
            "Buy gauntlets",
            "--due-on",
            "2026-08-01",
        )
        == 0
    )
    action_id = json_out(capsys)["id"]
    assert run_cli_json(db, "safety", "risk-actions", "--status", "open") == 0
    assert len(json_rows(capsys)) == 1
    assert (
        run_cli(
            db,
            "safety",
            "risk-action-done",
            str(action_id),
            "--actor",
            "ada",
            "--on",
            "2026-07-20",
        )
        == 0
    )


def test_safety_cli_coshh_and_drills(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    seed_person(db)
    capsys.readouterr()
    assert (
        run_cli_json(
            db,
            "safety",
            "coshh-add",
            "--actor",
            "ada",
            "--name",
            "Bleach",
            "--hazard-class",
            "corrosive",
            "--storage-location",
            "chemical store",
            "--assessed-on",
            "2026-01-15",
            "--review-due-on",
            "2027-01-15",
        )
        == 0
    )
    assert json_out(capsys)["slug"] == "bleach"
    assert run_cli_json(db, "safety", "coshh-list") == 0
    assert len(json_rows(capsys)) == 1
    assert run_cli_json(db, "safety", "coshh-timeline", "bleach") == 0
    assert [row["kind"] for row in json_rows(capsys)] == ["assessed", "review-due"]
    assert (
        run_cli_json(
            db,
            "safety",
            "drill-add",
            "--actor",
            "ada",
            "--code",
            "drill-001",
            "--kind",
            "fire",
            "--outcome",
            "pass",
            "--on",
            "2026-05-01",
            "--lead",
            "kim-keeper",
            "--participants",
            "12",
            "--duration-minutes",
            "18",
        )
        == 0
    )
    assert json_out(capsys)["code"] == "drill-001"
    assert run_cli_json(db, "safety", "drill-list", "--kind", "fire") == 0
    assert len(json_rows(capsys)) == 1
    assert run_cli_json(db, "safety", "drill-currency", "--as-of", "2026-06-01") == 1
    states = {row["kind"]: row["state"] for row in json_rows(capsys)}
    assert states["fire"] == "current" and states["evacuation"] == "never"
    assert run_cli_json(db, "safety", "summary", "--as-of", "2026-06-01") == 0
    assert json_out(capsys)["coshh_in_use"] == 1
