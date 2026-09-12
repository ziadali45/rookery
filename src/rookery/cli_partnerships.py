"""Partnership commands: partner organisations and agreements."""

from __future__ import annotations

import argparse

from rookery.cli_common import (
    SubParsers,
    add_as_of,
    add_choice_filter,
    add_command,
    add_group,
    add_notes,
    add_optional,
    add_required,
    add_slug_command,
    add_status_filter,
    add_to_status,
    add_within_days,
    emit_list,
    emit_one,
    parse_as_of,
)
from rookery.mou_reports import mous_expiring
from rookery.partner_mous import create_mou, list_mous, renew_mou, terminate_mou
from rookery.partner_orgs import (
    PARTNER_KINDS,
    PARTNER_STATUSES,
    change_partner_status,
    create_partner,
    get_partner,
    list_partners,
)
from rookery.store import Store
from rookery.validation import parse_date


def register(subparsers: SubParsers) -> None:
    group = add_group(subparsers, "partners", "partner organisations and agreements")
    add = add_command(group, "add", "add a partner organisation", actor=True)
    add_required(add, "--name")
    add.add_argument("--kind", required=True, choices=PARTNER_KINDS)
    add_optional(add, "--contact-name", "--contact-email")
    add_notes(add)
    listing = add_command(group, "list", "list partner organisations")
    add_status_filter(listing, PARTNER_STATUSES)
    add_choice_filter(listing, "--kind", PARTNER_KINDS)
    add_slug_command(group, "show", "show one partner organisation")
    status = add_slug_command(group, "status", "pause, end, or reactivate", actor=True)
    add_to_status(status, PARTNER_STATUSES)
    mou_add = add_command(group, "mou-add", "record an MOU with a partner", actor=True)
    add_required(mou_add, "--partner", "--title", "--starts-on", "--ends-on")
    add_notes(mou_add)
    mou_list = add_command(group, "mou-list", "list partner MOUs")
    add_optional(mou_list, "--partner")
    mou_renew = add_command(group, "mou-renew", "extend an MOU end date", actor=True)
    mou_renew.add_argument("mou_id", type=int)
    add_required(mou_renew, "--ends-on")
    mou_term = add_command(group, "mou-terminate", "terminate an MOU early", actor=True)
    mou_term.add_argument("mou_id", type=int)
    add_required(mou_term, "--on", "--reason")
    expiring = add_command(group, "mou-expiring", "MOUs expired or expiring soon")
    add_as_of(expiring)
    add_within_days(expiring, 90)


def run(store: Store, args: argparse.Namespace) -> int:
    verb = args.partners_command
    if verb == "add":
        partner = create_partner(
            store,
            actor=args.actor,
            name=args.name,
            kind=args.kind,
            contact_name=args.contact_name or "",
            contact_email=args.contact_email or "",
            notes=args.notes,
        )
        return emit_one(partner, args, f"partner {partner.slug} {partner.kind} {partner.status}")
    if verb == "list":
        partners = list_partners(store, status=args.status, kind=args.kind)
        columns = ["slug", "name", "kind", "status", "contact_email"]
        return emit_list(partners, args, columns, "no partner organisations")
    if verb == "show":
        partner = get_partner(store, args.slug)
        return emit_one(partner, args, f"{partner.slug} {partner.name} {partner.status}")
    if verb == "status":
        partner = change_partner_status(store, actor=args.actor, slug=args.slug, new_status=args.to)
        return emit_one(partner, args, f"partner {partner.slug} {partner.status}")
    if verb == "mou-add":
        mou = create_mou(
            store,
            actor=args.actor,
            partner_slug=args.partner,
            title=args.title,
            starts_on=parse_date(args.starts_on, field="starts-on"),
            ends_on=parse_date(args.ends_on, field="ends-on"),
            notes=args.notes,
        )
        return emit_one(mou, args, f"MOU {mou.id} {mou.partner_slug} ends {mou.ends_on}")
    if verb == "mou-list":
        mous = list_mous(store, partner_slug=args.partner)
        columns = ["id", "partner_slug", "title", "starts_on", "ends_on", "status"]
        return emit_list(mous, args, columns, "no partner MOUs")
    if verb == "mou-renew":
        mou = renew_mou(
            store,
            actor=args.actor,
            mou_id=args.mou_id,
            new_ends_on=parse_date(args.ends_on, field="ends-on"),
        )
        return emit_one(mou, args, f"MOU {mou.id} renewed to {mou.ends_on}")
    if verb == "mou-terminate":
        mou = terminate_mou(
            store,
            actor=args.actor,
            mou_id=args.mou_id,
            terminated_on=parse_date(args.on, field="on"),
            reason=args.reason,
        )
        return emit_one(mou, args, f"MOU {mou.id} terminated {mou.terminated_on}")
    rows = mous_expiring(store, as_of=parse_as_of(args), within_days=args.within_days)
    columns = ["id", "partner_slug", "title", "ends_on", "days_remaining", "state"]
    emit_list(rows, args, columns, "no MOUs expiring")
    return 1 if any(row.state == "expired" for row in rows) else 0
