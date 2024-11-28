"""CLI for grants: applications, deadlines, spend, summaries."""

from __future__ import annotations

import argparse

from rookery.cli_common import SubParsers, add_command, add_group, add_required, emit_list
from rookery.grant_deadlines import (
    add_deadline,
    due_soon_deadlines,
    list_deadlines,
    overdue_deadlines,
    submit_deadline,
)
from rookery.grant_reports import (
    expiring_grants,
    grant_portfolio,
    grants_by_funder,
    grants_by_status,
)
from rookery.grant_spend import link_cost, list_spend, spend_by_category, unlink_cost
from rookery.grants import (
    GRANT_STATUSES,
    change_grant_status,
    create_grant,
    get_grant,
    list_grants,
)
from rookery.money import format_cents, parse_cents
from rookery.render import emit_record
from rookery.store import Store
from rookery.validation import parse_date

_COLUMNS = ["slug", "funder", "status", "amount_cents", "spent_cents", "remaining_cents"]


def register(commands: SubParsers) -> None:
    group = add_group(commands, "grant", "grants, deadlines, and grant spend")
    add = add_command(group, "add", "record a grant application", actor=True)
    add_required(add, "--funder", "--title", "--amount", "--starts-on", "--ends-on")
    add.add_argument("--purpose", default="")
    add.add_argument("--category", default=None)
    listing = add_command(group, "list", "list grants")
    listing.add_argument("--status", choices=GRANT_STATUSES, default=None)
    listing.add_argument("--funder", default=None)
    show = add_command(group, "show", "show one grant")
    show.add_argument("slug")
    status = add_command(group, "status", "move a grant along its lifecycle", actor=True)
    status.add_argument("slug")
    status.add_argument("--to", required=True, choices=GRANT_STATUSES)
    deadline = add_command(group, "deadline", "add a reporting deadline", actor=True)
    deadline.add_argument("slug")
    add_required(deadline, "--label", "--due-on")
    deadline.add_argument("--note", default="")
    deadlines = add_command(group, "deadlines", "list reporting deadlines")
    deadlines.add_argument("--grant", default=None)
    submit = add_command(group, "submit", "submit a reporting deadline", actor=True)
    submit.add_argument("slug")
    add_required(submit, "--label", "--on")
    overdue = add_command(group, "overdue", "overdue reporting deadlines")
    add_required(overdue, "--as-of")
    due_soon = add_command(group, "due-soon", "reporting deadlines due soon")
    add_required(due_soon, "--as-of")
    due_soon.add_argument("--within-days", type=int, default=30)
    for verb, help_text in (
        ("link-cost", "attribute a cost to this grant"),
        ("unlink-cost", "remove a cost attribution"),
    ):
        command = add_command(group, verb, help_text, actor=True)
        command.add_argument("slug")
        command.add_argument("--cost-id", required=True, type=int)
    spend = add_command(group, "spend", "list costs attributed to a grant")
    spend.add_argument("slug")
    spend_category = add_command(group, "spend-by-category", "grant spend by category")
    spend_category.add_argument("slug")
    report = add_command(group, "report", "grant totals by status or funder")
    report.add_argument("--by", choices=("status", "funder"), default="status")
    expiring = add_command(group, "expiring", "awarded grants ending soon unspent")
    add_required(expiring, "--as-of")
    expiring.add_argument("--within-days", type=int, default=90)
    add_command(group, "portfolio", "whole-portfolio grant totals")


def run(store: Store, args: argparse.Namespace) -> int:
    verb = args.grant_command
    if verb == "add":
        grant = create_grant(
            store,
            actor=args.actor,
            funder=args.funder,
            title=args.title,
            amount_cents=parse_cents(args.amount),
            starts_on=parse_date(args.starts_on, field="starts-on"),
            ends_on=parse_date(args.ends_on, field="ends-on"),
            purpose=args.purpose,
            category=args.category,
        )
        text = f"grant {grant.slug} {grant.status} {format_cents(grant.amount_cents)}"
        return emit_record(grant, as_json=args.json, text=text)
    if verb == "expiring":
        expiring_rows = expiring_grants(
            store,
            as_of=parse_date(args.as_of, field="as-of"),
            within_days=args.within_days,
        )
        columns = ["slug", "funder", "ends_on", "remaining_cents", "days_left"]
        return emit_list(expiring_rows, args, columns, "no expiring grants")
    if verb == "portfolio":
        total = grant_portfolio(store)
        text = (
            f"grants {total.grant_count} amount {format_cents(total.amount_cents)}"
            f" spent {format_cents(total.spent_cents)}"
            f" remaining {format_cents(total.remaining_cents)}"
        )
        return emit_record(total, as_json=args.json, text=text)
    if verb == "report":
        rows = grants_by_status(store) if args.by == "status" else grants_by_funder(store)
        columns = ["group_key", "grant_count", "amount_cents", "spent_cents", "remaining_cents"]
        return emit_list(rows, args, columns, "no grants yet")
    if verb in ("link-cost", "unlink-cost"):
        action = link_cost if verb == "link-cost" else unlink_cost
        grant = action(store, actor=args.actor, grant_slug=args.slug, cost_id=args.cost_id)
        text = f"grant {grant.slug} remaining {format_cents(grant.remaining_cents)}"
        return emit_record(grant, as_json=args.json, text=text)
    if verb == "spend":
        columns = ["cost_id", "category", "amount_cents", "incurred_on"]
        return emit_list(list_spend(store, args.slug), args, columns, "no grant spend yet")
    if verb == "spend-by-category":
        columns = ["category", "cost_count", "amount_cents", "share_basis_points"]
        category_rows = spend_by_category(store, args.slug)
        return emit_list(category_rows, args, columns, "no grant spend yet")
    if verb == "submit":
        row = submit_deadline(
            store,
            actor=args.actor,
            grant_slug=args.slug,
            label=args.label,
            submitted_on=parse_date(args.on, field="on"),
        )
        return emit_record(row, as_json=args.json, text=f"deadline {row.label} submitted")
    if verb == "overdue":
        columns = ["grant_slug", "label", "due_on", "days_overdue"]
        overdue_rows = overdue_deadlines(store, as_of=parse_date(args.as_of, field="as-of"))
        return emit_list(overdue_rows, args, columns, "no overdue grant deadlines")
    if verb == "due-soon":
        columns = ["grant_slug", "label", "due_on", "days_left"]
        due_rows = due_soon_deadlines(
            store,
            as_of=parse_date(args.as_of, field="as-of"),
            within_days=args.within_days,
        )
        return emit_list(due_rows, args, columns, "no grant deadlines due soon")
    if verb == "deadline":
        row = add_deadline(
            store,
            actor=args.actor,
            grant_slug=args.slug,
            label=args.label,
            due_on=parse_date(args.due_on, field="due-on"),
            note=args.note,
        )
        return emit_record(row, as_json=args.json, text=f"deadline {row.label} due {row.due_on}")
    if verb == "deadlines":
        columns = ["grant_slug", "label", "due_on", "submitted_on"]
        return emit_list(
            list_deadlines(store, grant_slug=args.grant), args, columns, "no grant deadlines"
        )
    if verb == "status":
        grant = change_grant_status(store, actor=args.actor, slug=args.slug, new_status=args.to)
        return emit_record(grant, as_json=args.json, text=f"grant {grant.slug} {grant.status}")
    if verb == "show":
        grant = get_grant(store, args.slug)
        text = f"grant {grant.slug} {grant.status} remaining {format_cents(grant.remaining_cents)}"
        return emit_record(grant, as_json=args.json, text=text)
    return emit_list(
        list_grants(store, status=args.status, funder=args.funder),
        args,
        _COLUMNS,
        "no grants yet",
    )
