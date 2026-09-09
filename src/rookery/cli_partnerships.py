"""Partnership commands: partner organisations and agreements."""

from __future__ import annotations

import argparse

from rookery.cli_common import (
    SubParsers,
    add_choice_filter,
    add_command,
    add_group,
    add_notes,
    add_optional,
    add_required,
    add_slug_command,
    add_status_filter,
    add_to_status,
    emit_list,
    emit_one,
)
from rookery.partner_orgs import (
    PARTNER_KINDS,
    PARTNER_STATUSES,
    change_partner_status,
    create_partner,
    get_partner,
    list_partners,
)
from rookery.store import Store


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
    partner = change_partner_status(store, actor=args.actor, slug=args.slug, new_status=args.to)
    return emit_one(partner, args, f"partner {partner.slug} {partner.status}")
