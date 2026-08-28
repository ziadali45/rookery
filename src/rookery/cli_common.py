"""Shared CLI argument helpers: one home for repeated flag shapes."""

from __future__ import annotations

import argparse
from collections.abc import Callable, Sequence
from datetime import date, datetime
from typing import TYPE_CHECKING, TypeAlias, TypeVar

from rookery.render import Record, emit_record, emit_records
from rookery.slug_entities import SlugEntity
from rookery.store import Store
from rookery.validation import parse_date, parse_timestamp

T = TypeVar("T", bound=Record)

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


def add_required(parser: argparse.ArgumentParser, *flags: str) -> None:
    """Required text flags sharing one declaration shape."""
    for flag in flags:
        parser.add_argument(flag, required=True)


def add_required_ints(parser: argparse.ArgumentParser, *flags: str) -> None:
    for flag in flags:
        parser.add_argument(flag, required=True, type=int)


def add_optional(parser: argparse.ArgumentParser, *flags: str) -> None:
    """Optional text filters; absence stays None, never a default value."""
    for flag in flags:
        parser.add_argument(flag, default=None)


def add_actor(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--actor", required=True, help="name recorded in the audit trail")


def add_as_of(parser: argparse.ArgumentParser) -> None:
    """Optional as-of date; omitted means today at parse time."""
    parser.add_argument("--as-of", default=None, help="YYYY-MM-DD; default today")


def parse_as_of(args: argparse.Namespace) -> date:
    value = getattr(args, "as_of", None)
    return parse_date(value, field="as-of") if value else date.today()


def add_to_status(parser: argparse.ArgumentParser, choices: tuple[str, ...]) -> None:
    """Required target-status flag shared by every status verb."""
    parser.add_argument("--to", required=True, choices=choices)


def add_within_days(parser: argparse.ArgumentParser, default: int = 30) -> None:
    parser.add_argument("--within-days", type=int, default=default)


def add_csv(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--csv", action="store_true", help="emit CSV rows")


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


def add_optional_on(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--on", default=None, help="YYYY-MM-DD")


def add_notes(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--notes", default="")


def add_choice_filter(parser: argparse.ArgumentParser, flag: str, choices: Sequence[str]) -> None:
    """Optional list filter constrained to a domain's declared values."""
    parser.add_argument(flag, choices=tuple(choices), default=None)


def add_status_filter(parser: argparse.ArgumentParser, statuses: Sequence[str]) -> None:
    add_choice_filter(parser, "--status", statuses)


def parse_optional_timestamp(text: str | None, *, field: str) -> datetime | None:
    """An omitted optional timestamp stays None; a given one must parse."""
    return parse_timestamp(text, field=field) if text else None


def parse_optional_date(text: str | None, *, field: str) -> date | None:
    return parse_date(text, field=field) if text else None


def emit_list(
    records: Sequence[Record], args: argparse.Namespace, columns: list[str], empty: str
) -> int:
    """List-command ending: rows, or exit 1 when the list is empty."""
    return emit_records(records, as_json=args.json, columns=columns, empty_text=empty)


def emit_one(record: Record, args: argparse.Namespace, text: str) -> int:
    """Single-record command ending; the json flag comes from args."""
    return emit_record(record, as_json=args.json, text=text)


def add_slug_command(
    commands: SubParsers, name: str, help_text: str, *, actor: bool = False
) -> argparse.ArgumentParser:
    """Register a verb addressed by one positional slug."""
    parser = add_command(commands, name, help_text, actor=actor)
    parser.add_argument("slug")
    return parser


def add_code_command(
    commands: SubParsers, name: str, help_text: str, *, actor: bool = False
) -> argparse.ArgumentParser:
    """Register a verb addressed by one positional code."""
    parser = add_command(commands, name, help_text, actor=actor)
    parser.add_argument("code")
    return parser


def add_list_show(
    commands: SubParsers, *, list_help: str, show_help: str
) -> tuple[argparse.ArgumentParser, argparse.ArgumentParser]:
    """Register the list/show pair every catalogue entity exposes."""
    listing = add_command(commands, "list", list_help)
    show = add_slug_command(commands, "show", show_help)
    return listing, show


def run_slug_list(
    entity: SlugEntity[T],
    store: Store,
    args: argparse.Namespace,
    columns: list[str],
    empty: str,
) -> int:
    """List one slug entity; empty is a negative answer, never success."""
    return emit_list(entity.list(store), args, columns, empty)


def run_slug_show(
    entity: SlugEntity[T],
    store: Store,
    args: argparse.Namespace,
    text: Callable[[T], str],
) -> int:
    """Show one slug entity; the domain supplies only its text shape."""
    record = entity.get(store, args.slug)
    return emit_record(record, as_json=args.json, text=text(record))
