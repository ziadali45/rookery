import pytest

from helpers import (
    add_person_cli,
    add_species_cli,
    admit_patient_cli,
    json_out,
    json_rows,
    run_cli,
    run_cli_json,
)

SITE_ADD = (
    "release",
    "site",
    "add",
    "--actor",
    "ada",
    "--name",
    "High Aviary",
    "--habitat",
    "aviary",
)


def test_release_site_cli_round_trip(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert run_cli(db, "release", "site", "list") == 1
    assert "no release sites yet" in capsys.readouterr().out
    assert run_cli(db, *SITE_ADD, "--latitude-microdeg", "53800000") == 2
    assert "given together" in capsys.readouterr().err
    assert run_cli(db, *SITE_ADD) == 0
    assert "added release site high-aviary" in capsys.readouterr().out
    assert run_cli_json(db, "release", "site", "list", "--status", "active") == 0
    assert json_rows(capsys)[0]["slug"] == "high-aviary"
    assert run_cli(db, "release", "site", "retire", "high-aviary", "--actor", "ada") == 0
    assert "retired release site high-aviary" in capsys.readouterr().out
    assert run_cli(db, "release", "site", "list", "--status", "active") == 1


def seed_ready_cli(db: str) -> None:
    assert add_species_cli(db, extra=("--release-min-weight-g", "1200")) == 0
    assert add_person_cli(db) == 0
    assert add_person_cli(db, name="Victor Vet", email="victor@example.org") == 0
    assert admit_patient_cli(db, extra=("--weight-g", "1300")) == 0
    for status in ("stabilising", "in-care", "ready-for-release"):
        assert (
            run_cli(db, "patient", "transition", "kite-001", "--actor", "ada", "--to", status) == 0
        )


ASSESS = (
    "release",
    "assess",
    "--actor",
    "ada",
    "--patient",
    "kite-001",
    "--assessor",
    "vera-vet",
    "--assessed-on",
    "2026-12-27",
    "--criterion",
    "mobility=pass:strong flight",
    "--criterion",
    "feeding=pass",
    "--criterion",
    "predator-awareness=na",
)


def test_release_assess_cli(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    seed_ready_cli(db)
    capsys.readouterr()
    assert run_cli(db, *ASSESS, "--criterion", "weight=pass") == 2
    assert "derived" in capsys.readouterr().err
    assert run_cli_json(db, *ASSESS) == 0
    payload = json_out(capsys)
    assert payload["overall"] == "passed"
    assert payload["expires_on"] == "2027-01-10"
    assert {row["criterion"] for row in payload["criteria"]} == {
        "weight",
        "habitat",
        "quarantine",
        "mobility",
        "feeding",
        "predator-awareness",
    }


def test_release_sign_list_and_gate_cli(db: str, capsys: pytest.CaptureFixture[str]) -> None:
    seed_ready_cli(db)
    assert run_cli(db, *ASSESS) == 0
    capsys.readouterr()
    sign = ("release", "sign", "1", "--actor", "ada", "--signer")
    assert run_cli(db, *sign, "vera-vet") == 1
    assert "different vet" in capsys.readouterr().err
    assert run_cli(db, *sign, "victor-vet") == 0
    assert "signed off by victor-vet" in capsys.readouterr().out
    assert run_cli_json(db, "release", "list", "kite-001") == 0
    assert json_rows(capsys)[0]["signed_by_slug"] == "victor-vet"
    sighting = (
        "release",
        "sighting",
        "add",
        "--actor",
        "ada",
        "--patient",
        "kite-001",
        "--seen-at",
        "2026-12-28T01:00:00Z",
        "--observer",
        "Ranger Jo",
        "--condition",
        "stable",
    )
    assert run_cli(db, *sighting) == 1
    assert "sightings follow release" in capsys.readouterr().err
    transition = ("patient", "transition", "kite-001", "--actor", "ada", "--to", "released")
    assert run_cli(db, *transition) == 0
    assert "now released" in capsys.readouterr().out
    assert run_cli(db, "release", "sighting", "list", "kite-001") == 1
    assert "no sightings yet" in capsys.readouterr().out
