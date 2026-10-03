"""CLI invocation helpers: one home for repeated argument lists.

Tests state only what differs from the defaults; flag names are
written once here so a rename is a one-file edit.
"""

from __future__ import annotations

import json
from typing import Any

import pytest

from rookery.cli import main


def run_cli(db: str, *args: str) -> int:
    return main(["--db", db, *args])


def run_cli_json(db: str, *args: str) -> int:
    return main(["--db", db, "--json", *args])


def json_out(capsys: pytest.CaptureFixture[str]) -> Any:
    """Parse the JSON document a CLI command just printed."""
    return json.loads(capsys.readouterr().out)


def json_rows(capsys: pytest.CaptureFixture[str]) -> Any:
    """Parse the ``rows`` list a JSON list command just printed."""
    return json_out(capsys)["rows"]


def _flag_args(flags: dict[str, object]) -> list[str]:
    args: list[str] = []
    for name, value in flags.items():
        if value is None or value is False:
            continue
        args.append("--" + name.replace("_", "-"))
        if value is not True:
            args.append(str(value))
    return args


def _call(db: str, *parts: str, extra: tuple[str, ...] = (), **flags: object) -> int:
    return run_cli(db, *parts, *_flag_args(flags), *extra)


def add_species_cli(
    db: str,
    *,
    name: str = "Red kite",
    diet_class: str = "carnivore",
    habitat: str = "aviary",
    size_class: str = "large",
    actor: str = "ada",
    extra: tuple[str, ...] = (),
) -> int:
    return _call(
        db,
        "species",
        "add",
        extra=extra,
        actor=actor,
        name=name,
        diet_class=diet_class,
        habitat=habitat,
        size_class=size_class,
    )


def add_enclosure_cli(
    db: str,
    *,
    name: str = "North Aviary",
    habitat: str = "aviary",
    capacity_units: int = 8,
    actor: str = "ada",
    extra: tuple[str, ...] = (),
) -> int:
    return _call(
        db,
        "enclosure",
        "add",
        extra=extra,
        actor=actor,
        name=name,
        habitat=habitat,
        capacity_units=capacity_units,
    )


def admit_patient_cli(
    db: str,
    *,
    code: str = "kite-001",
    species: str = "red-kite",
    name: str = "Kite patient",
    actor: str = "ada",
    extra: tuple[str, ...] = ("--admitted-at", "2026-12-01T09:00:00+00:00"),
) -> int:
    return _call(
        db,
        "patient",
        "admit",
        extra=extra,
        actor=actor,
        code=code,
        species=species,
        name=name,
    )


def add_person_cli(
    db: str,
    *,
    name: str = "Vera Vet",
    email: str = "vera@example.org",
    role: str = "vet",
    joined_on: str = "2026-01-05",
    actor: str = "ada",
    extra: tuple[str, ...] = (),
) -> int:
    return _call(
        db,
        "people",
        "add",
        extra=extra,
        actor=actor,
        name=name,
        email=email,
        role=role,
        joined_on=joined_on,
    )


def add_exam_cli(db: str, *extra: str) -> int:
    return _call(
        db,
        "exam",
        "add",
        extra=extra,
        actor="ada",
        patient="kite-001",
        examiner="vera-vet",
        examined_at="2026-12-21T10:30:00Z",
        findings="Wing droop, alert",
        prognosis="fair",
        body_condition=4,
    )


def create_care_plan_cli(db: str, *extra: str) -> int:
    return _call(
        db,
        "care-plan",
        "create",
        extra=extra,
        actor="ada",
        patient="kite-001",
        created_by="vera-vet",
        starts_on="2026-12-21",
        ends_on="2026-12-28",
        feeding="Two mice daily",
        medication="Meloxicam:500:24:oral",
    )


def add_shift_cli(db: str, *extra: str) -> int:
    return _call(
        db,
        "shift",
        "add",
        extra=extra,
        actor="ada",
        person="vera-vet",
        role="vet",
        starts_at="2026-12-22T08:00:00+00:00",
        ends_at="2026-12-22T16:00:00+00:00",
    )


def add_stock_item_cli(db: str, *extra: str) -> int:
    return _call(
        db,
        "stock",
        "item",
        "add",
        extra=extra,
        actor="ada",
        name="Meloxicam",
        kind="medicine",
        unit="millilitre",
    )


def add_grant_cli(db: str, *extra: str) -> int:
    return _call(
        db,
        "grant",
        "add",
        extra=extra,
        actor="ada",
        funder="River Trust",
        title="Aviary Roof",
        amount="5000.00",
        starts_on="2027-01-01",
        ends_on="2027-12-31",
        category="facilities",
    )


def set_budget_cli(
    db: str, *, year: int = 2026, category: str = "food", amount: str = "1200.00"
) -> int:
    return _call(db, "budget", "set", actor="ada", year=year, category=category, amount=amount)


def add_cost_cli(
    db: str, *, category: str = "food", amount: str = "100.00", on: str = "2026-12-01"
) -> int:
    return _call(db, "cost", "add", actor="ada", category=category, amount=amount, on=on)


def receive_batch_cli(db: str, *extra: str) -> int:
    return _call(
        db,
        "stock",
        "batch",
        "receive",
        extra=extra,
        actor="ada",
        item="meloxicam",
        lot_code="lot-a",
        quantity_milli=10000,
        received_on="2026-12-01",
        expiry_on="2027-06-01",
        unit_cost_cents=250,
    )
