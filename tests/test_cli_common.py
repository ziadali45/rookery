"""Shared parser builders: group dests and the actor flag shape."""

from __future__ import annotations

import argparse
from datetime import date

import pytest

from rookery.cli_common import (
    add_amount,
    add_as_of,
    add_choice_filter,
    add_command,
    add_group,
    add_list_show,
    add_notes,
    add_on_date,
    add_optional,
    add_period,
    add_required,
    add_required_ints,
    add_slug_command,
    add_status_filter,
    add_to_status,
    add_within_days,
    emit_one,
    parse_as_of,
    parse_optional_date,
    parse_optional_timestamp,
    parse_period,
    run_slug_list,
    run_slug_show,
)
from rookery.errors import InvalidInputError
from rookery.membership_tiers import TIERS, create_tier
from rookery.store import Store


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


def test_slug_list_show_pair(store: Store, capsys: pytest.CaptureFixture[str]) -> None:
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    group = add_group(commands, "tier", "tiers")
    add_list_show(group, list_help="list tiers", show_help="show a tier")
    add_slug_command(group, "retire", "retire a tier", actor=True)
    args = parser.parse_args(["tier", "show", "friend"])
    assert (args.tier_command, args.slug) == ("show", "friend")
    empty = argparse.Namespace(json=False)
    assert run_slug_list(TIERS, store, empty, ["slug"], "no tiers yet") == 1
    assert "no tiers yet" in capsys.readouterr().out
    create_tier(store, actor="ada", name="Friend", price_cents=1200, duration_days=365)
    show = argparse.Namespace(json=False, slug="friend")
    assert run_slug_show(TIERS, store, show, lambda tier: tier.name) == 0
    assert capsys.readouterr().out.strip() == "Friend"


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


def test_choice_filters_and_optional_parsing() -> None:
    parser = argparse.ArgumentParser()
    add_status_filter(parser, ("open", "done"))
    add_choice_filter(parser, "--kind", ("food", "medicine"))
    args = parser.parse_args(["--status", "open"])
    assert args.status == "open"
    assert args.kind is None
    with pytest.raises(SystemExit):
        parser.parse_args(["--status", "bogus"])
    assert parse_optional_timestamp(None, field="at") is None
    moment = parse_optional_timestamp("2026-12-20T09:00:00+02:00", field="at")
    assert moment is not None and moment.hour == 7
    assert parse_optional_date("", field="on") is None
    with pytest.raises(InvalidInputError):
        parse_optional_timestamp("2026-12-20 09:00", field="at")


def test_as_of_defaults_to_today() -> None:
    parser = argparse.ArgumentParser()
    add_as_of(parser)
    assert parse_as_of(parser.parse_args([])) == date.today()
    assert parse_as_of(parser.parse_args(["--as-of", "2026-06-01"])) == date(2026, 6, 1)


def test_to_status_and_within_days() -> None:
    parser = argparse.ArgumentParser()
    add_to_status(parser, ("active", "done"))
    add_within_days(parser, 90)
    args = parser.parse_args(["--to", "active"])
    assert (args.to, args.within_days) == ("active", 90)
    with pytest.raises(SystemExit):
        parser.parse_args(["--to", "bogus"])


def test_bulk_flag_helpers() -> None:
    parser = argparse.ArgumentParser()
    add_required(parser, "--patient", "--observer")
    add_required_ints(parser, "--minutes")
    add_optional(parser, "--species")
    args = parser.parse_args(["--patient", "kite-001", "--observer", "kim", "--minutes", "30"])
    assert (args.patient, args.observer, args.minutes, args.species) == (
        "kite-001",
        "kim",
        30,
        None,
    )
    with pytest.raises(SystemExit):
        parser.parse_args(["--patient", "kite-001", "--minutes", "30"])


def test_emit_one_uses_the_args_json_flag(store: Store, capsys: pytest.CaptureFixture[str]) -> None:
    tier = create_tier(store, actor="ada", name="Friend", price_cents=1200, duration_days=365)
    assert emit_one(tier, argparse.Namespace(json=False), "friend tier") == 0
    assert capsys.readouterr().out == "friend tier\n"
    assert emit_one(tier, argparse.Namespace(json=True), "friend tier") == 0
    assert '"slug": "friend"' in capsys.readouterr().out
