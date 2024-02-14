"""Shared CLI argument helpers: one home for repeated flag shapes."""

from __future__ import annotations

import argparse
from datetime import date
from typing import TYPE_CHECKING, TypeAlias

from rookery.validation import parse_date

if TYPE_CHECKING:
    SubParsers: TypeAlias = argparse._SubParsersAction[argparse.ArgumentParser]
else:  # _SubParsersAction is not subscriptable at runtime
    SubParsers: TypeAlias = argparse._SubParsersAction  # type: ignore[type-arg]


def add_group(commands: SubParsers, name: str, help_text: str) -> SubParsers:
    """Register a command group; its verbs land in ``<name>_command``."""
    group = commands.add_parser(name, help=help_text)
    dest = f"{name.replace('-', '_')}_command"
    return group.add_subparsers(dest=dest, required=True)


def add_command(
    commands: SubParsers, name: str, help_text: str, *, actor: bool = False
) -> argparse.ArgumentParser:
    """Register one leaf command, with the audit actor when it mutates."""
    parser = commands.add_parser(name, help=help_text)
    if actor:
        add_actor(parser)
    return parser


def add_actor(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--actor", required=True, help="name recorded in the audit trail")


def add_period(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--from", dest="start", default=None, help="YYYY-MM-DD")
    parser.add_argument("--to", dest="end", default=None, help="YYYY-MM-DD")


def parse_period(args: argparse.Namespace) -> tuple[date | None, date | None]:
    start = parse_date(args.start, field="from") if args.start else None
    end = parse_date(args.end, field="to") if args.end else None
    return start, end


def add_amount(parser: argparse.ArgumentParser, *, help_text: str) -> None:
    parser.add_argument("--amount", required=True, help=help_text)


def add_on_date(parser: argparse.ArgumentParser, *, help_text: str) -> None:
    parser.add_argument("--on", required=True, help=help_text)


def add_notes(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--notes", default="")
