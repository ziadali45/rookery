"""Shared parser builders: group dests and the actor flag shape."""

from __future__ import annotations

import argparse

import pytest

from rookery.cli_common import (
    add_amount,
    add_command,
    add_group,
    add_notes,
    add_on_date,
    add_period,
    parse_period,
)


def test_group_and_command_builders() -> None:
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    care = add_group(commands, "care-plan", "manage care plans")
    create = add_command(care, "create", "create a plan", actor=True)
    create.add_argument("--patient", required=True)
    add_command(care, "list", "list plans")
    args = parser.parse_args(["care-plan", "create", "--actor", "ada", "--patient", "kite-001"])
    assert args.command == "care-plan"
    assert args.care_plan_command == "create"
    assert args.actor == "ada"
    with pytest.raises(SystemExit):
        parser.parse_args(["care-plan", "create", "--patient", "kite-001"])


def test_period_parsing() -> None:
    parser = argparse.ArgumentParser()
    add_period(parser)
    args = parser.parse_args(["--from", "2026-12-01", "--to", "2026-12-31"])
    start, end = parse_period(args)
    assert start is not None and start.isoformat() == "2026-12-01"
    assert end is not None and end.isoformat() == "2026-12-31"
    assert parse_period(parser.parse_args([])) == (None, None)


def test_shared_argument_helpers() -> None:
    parser = argparse.ArgumentParser()
    add_amount(parser, help_text="amount")
    add_on_date(parser, help_text="date")
    add_notes(parser)
    args = parser.parse_args(["--amount", "1.00", "--on", "2026-12-20"])
    assert args.amount == "1.00"
    assert args.on == "2026-12-20"
    assert args.notes == ""
    with pytest.raises(SystemExit):
        parser.parse_args(["--on", "2026-12-20"])
