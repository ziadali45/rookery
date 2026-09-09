"""CLI for the unified compliance calendar."""

from __future__ import annotations

import argparse

from rookery.cli_common import (
    SubParsers,
    add_as_of,
    add_choice_filter,
    add_command,
    add_group,
    add_required,
    add_slug_command,
    add_to_status,
    add_within_days,
    emit_list,
    parse_as_of,
)
from rookery.compliance_calendar import compliance_calendar
from rookery.compliance_summary import compliance_summary
from rookery.obligations import (
    OBLIGATION_STATUSES,
    RECURRENCES,
    close_obligation,
    create_obligation,
    list_obligations,
    overdue_obligations,
)
from rookery.render import emit_record
from rookery.store import Store
from rookery.validation import parse_date


def register(commands: SubParsers) -> None:
    group = add_group(commands, "compliance", "unified compliance deadlines")
    calendar = add_command(group, "calendar", "all deadlines in one queue")
    add_as_of(calendar)
    add_within_days(calendar, 90)
    calendar.add_argument("--overdue-only", action="store_true")
    summary = add_command(group, "summary", "headline compliance counts")
    add_as_of(summary)
    add_within_days(summary, 90)
    add = add_command(group, "obligation-add", "register an obligation", actor=True)
    add_required(add, "--title", "--owner", "--due-on")
    add.add_argument("--recurrence", default="once", choices=RECURRENCES)
    listing = add_command(group, "obligation-list", "list obligations")
    add_choice_filter(listing, "--status", OBLIGATION_STATUSES)
    listing.add_argument("--owner", default=None)
    overdue = add_command(group, "obligation-overdue", "open obligations past due")
    add_as_of(overdue)
    close = add_slug_command(group, "obligation-close", "close an obligation", actor=True)
    add_to_status(close, OBLIGATION_STATUSES)
    add_required(close, "--on")


def run(store: Store, args: argparse.Namespace) -> int:
    verb = args.compliance_command
    if verb == "summary":
        summary = compliance_summary(store, as_of=parse_as_of(args), within_days=args.within_days)
        return emit_record(
            summary,
            as_json=args.json,
            text=(
                f"{summary.deadlines} deadline(s), {summary.overdue} overdue, "
                f"{summary.due_within_7_days} due within 7 days"
            ),
        )
    if verb == "obligation-add":
        obligation = create_obligation(
            store,
            actor=args.actor,
            title=args.title,
            owner=args.owner,
            due_on=parse_date(args.due_on, field="due-on"),
            recurrence=args.recurrence,
        )
        return emit_record(
            obligation,
            as_json=args.json,
            text=f"{obligation.slug} due {obligation.due_on}",
        )
    if verb == "obligation-list":
        return emit_list(
            list_obligations(store, status=args.status, owner=args.owner),
            args,
            ["slug", "title", "owner", "due_on", "recurrence", "status"],
            "no obligations",
        )
    if verb == "obligation-overdue":
        return emit_list(
            overdue_obligations(store, as_of=parse_as_of(args)),
            args,
            ["slug", "title", "owner", "due_on", "recurrence"],
            "no overdue obligations",
        )
    if verb == "obligation-close":
        obligation = close_obligation(
            store,
            actor=args.actor,
            slug=args.slug,
            new_status=args.to,
            completed_on=parse_date(args.on, field="on"),
        )
        return emit_record(
            obligation,
            as_json=args.json,
            text=f"{obligation.slug} {obligation.status}",
        )
    rows = compliance_calendar(store, as_of=parse_as_of(args), within_days=args.within_days)
    if args.overdue_only:
        rows = [row for row in rows if row.overdue]
    return emit_list(
        rows,
        args,
        ["due_on", "kind", "label", "days_remaining", "overdue"],
        "no deadlines",
    )
