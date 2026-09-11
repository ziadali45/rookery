"""CLI for grants: applications, deadlines, spend, summaries."""

from __future__ import annotations

import argparse

from rookery.cli_common import SubParsers, add_command, add_group, add_required, emit_list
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
