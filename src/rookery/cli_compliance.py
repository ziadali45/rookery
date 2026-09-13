"""CLI for the unified compliance calendar."""

from __future__ import annotations

import argparse

from rookery.cli_common import (
    SubParsers,
    add_as_of,
    add_command,
    add_group,
    add_within_days,
    emit_list,
    parse_as_of,
)
from rookery.compliance_calendar import compliance_calendar
from rookery.store import Store


def register(commands: SubParsers) -> None:
    group = add_group(commands, "compliance", "unified compliance deadlines")
    calendar = add_command(group, "calendar", "all deadlines in one queue")
    add_as_of(calendar)
    add_within_days(calendar, 90)
    calendar.add_argument("--overdue-only", action="store_true")


def run(store: Store, args: argparse.Namespace) -> int:
    rows = compliance_calendar(store, as_of=parse_as_of(args), within_days=args.within_days)
    if args.overdue_only:
        rows = [row for row in rows if row.overdue]
    return emit_list(
        rows,
        args,
        ["due_on", "kind", "label", "days_remaining", "overdue"],
        "no deadlines",
    )
