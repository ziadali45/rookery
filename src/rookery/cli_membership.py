"""CLI for memberships: tiers, joining, renewals, member status."""

from __future__ import annotations

import argparse

from rookery.cli_common import (
    SubParsers,
    add_command,
    add_group,
    add_required,
    add_required_ints,
    emit_list,
)
from rookery.members import join_member, list_periods
from rookery.membership_renewals import member_statuses, renew_member
from rookery.membership_tiers import create_tier, list_tiers
from rookery.render import emit_record
from rookery.store import Store
from rookery.validation import parse_date


def register(commands: SubParsers) -> None:
    group = add_group(commands, "member", "membership tiers, members, renewals")
    tier_add = add_command(group, "tier-add", "add a membership tier", actor=True)
    add_required(tier_add, "--name")
    add_required_ints(tier_add, "--price-cents", "--duration-days")
    tier_add.add_argument("--benefits", default="")
    add_command(group, "tier-list", "list membership tiers")
    join = add_command(group, "join", "join a new member", actor=True)
    add_required(join, "--name", "--email", "--tier", "--starts-on")
    join.add_argument("--amount-cents", type=int)
    join.add_argument("--donation-receipt", default="")
    renew = add_command(group, "renew", "renew an existing member", actor=True)
    add_required(renew, "--member", "--tier", "--starts-on")
    renew.add_argument("--amount-cents", type=int)
    renew.add_argument("--donation-receipt", default="")
    periods = add_command(group, "periods", "list a member's periods")
    add_required(periods, "--member")
    status = add_command(group, "status", "member status report")
    add_required(status, "--as-of")
    status.add_argument("--within-days", type=int, default=30)


def run(store: Store, args: argparse.Namespace) -> int:
    verb = args.member_command
    if verb == "tier-add":
        tier = create_tier(
            store,
            actor=args.actor,
            name=args.name,
            price_cents=args.price_cents,
            duration_days=args.duration_days,
            benefits=args.benefits,
        )
        return emit_record(tier, as_json=args.json, text=f"tier {tier.slug} added")
    if verb == "tier-list":
        columns = ["slug", "name", "price_cents", "duration_days"]
        return emit_list(list_tiers(store), args, columns, "no membership tiers yet")
    if verb == "join":
        period = join_member(
            store,
            actor=args.actor,
            name=args.name,
            email=args.email,
            tier_slug=args.tier,
            starts_on=parse_date(args.starts_on, field="starts_on"),
            amount_cents=args.amount_cents,
            donation_receipt=args.donation_receipt,
        )
        text = f"member {period.member_slug} joined until {period.ends_on}"
        return emit_record(period, as_json=args.json, text=text)
    if verb == "renew":
        period = renew_member(
            store,
            actor=args.actor,
            member_slug=args.member,
            tier_slug=args.tier,
            starts_on=parse_date(args.starts_on, field="starts_on"),
            amount_cents=args.amount_cents,
            donation_receipt=args.donation_receipt,
        )
        text = f"member {period.member_slug} renewed until {period.ends_on}"
        return emit_record(period, as_json=args.json, text=text)
    if verb == "periods":
        columns = ["tier_slug", "starts_on", "ends_on", "amount_cents"]
        return emit_list(list_periods(store, args.member), args, columns, "no periods yet")
    rows = member_statuses(
        store, as_of=parse_date(args.as_of, field="as_of"), within_days=args.within_days
    )
    columns = ["member_slug", "tier_slug", "ends_on", "status", "days_remaining"]
    status = emit_list(rows, args, columns, "no members yet")
    return 1 if any(row.status == "lapsed" for row in rows) else status
