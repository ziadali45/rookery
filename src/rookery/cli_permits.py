"""CLI for permits and compliance reporting."""

from __future__ import annotations

import argparse
from datetime import date

from rookery.cli_common import (
    SubParsers,
    add_choice_filter,
    add_command,
    add_group,
    add_required,
    add_slug_command,
    emit_list,
)
from rookery.permit_species import cover_species, list_coverage, uncover_species
from rookery.permit_status import change_permit_status
from rookery.permits import PERMIT_STATUSES, PERMIT_TYPES, create_permit, get_permit, list_permits
from rookery.render import emit, emit_record
from rookery.store import Store
from rookery.validation import parse_date

_COLUMNS = ["slug", "permit_type", "authority", "expires_on", "status", "validity"]


def register(commands: SubParsers) -> None:
    group = add_group(commands, "permit", "legal permits and compliance")
    add = add_command(group, "add", "register a permit", actor=True)
    add_required(add, "--name", "--authority", "--issued-on", "--expires-on")
    add.add_argument("--type", dest="permit_type", required=True, choices=PERMIT_TYPES)
    add.add_argument("--reference", default="")
    add.add_argument("--conditions", default="")
    listing = add_command(group, "list", "list permits")
    add_choice_filter(listing, "--type", PERMIT_TYPES)
    add_choice_filter(listing, "--status", PERMIT_STATUSES)
    listing.add_argument("--authority", default=None)
    listing.add_argument("--as-of", default=None)
    show = add_slug_command(group, "show", "show one permit")
    show.add_argument("--as-of", default=None)
    status = add_slug_command(group, "status", "suspend, reinstate, or revoke", actor=True)
    status.add_argument("--to", required=True, choices=PERMIT_STATUSES)
    status.add_argument("--reason", default="")
    cover = add_slug_command(group, "cover", "cover a species", actor=True)
    add_required(cover, "--species")
    cover.add_argument("--max-individuals", type=int, default=None)
    uncover = add_slug_command(group, "uncover", "remove species coverage", actor=True)
    add_required(uncover, "--species")
    coverage = add_command(group, "coverage", "list species coverage")
    coverage.add_argument("--permit", default=None)
    coverage.add_argument("--species", default=None)


def _as_of(args: argparse.Namespace) -> date:
    return parse_date(args.as_of, field="as-of") if args.as_of else date.today()


def run(store: Store, args: argparse.Namespace) -> int:
    verb = args.permit_command
    if verb == "add":
        permit = create_permit(
            store,
            actor=args.actor,
            name=args.name,
            permit_type=args.permit_type,
            authority=args.authority,
            issued_on=parse_date(args.issued_on, field="issued-on"),
            expires_on=parse_date(args.expires_on, field="expires-on"),
            reference=args.reference,
            conditions=args.conditions,
        )
        return emit_record(
            permit, as_json=args.json, text=f"{permit.slug} until {permit.expires_on}"
        )
    if verb == "list":
        return emit_list(
            list_permits(
                store,
                permit_type=args.type,
                status=args.status,
                authority=args.authority,
                as_of=_as_of(args),
            ),
            args,
            _COLUMNS,
            "no permits",
        )
    if verb == "cover":
        coverage = cover_species(
            store,
            actor=args.actor,
            permit_slug=args.slug,
            species_slug=args.species,
            max_individuals=args.max_individuals,
        )
        return emit_record(
            coverage,
            as_json=args.json,
            text=f"{coverage.permit_slug} covers {coverage.species_slug}",
        )
    if verb == "uncover":
        uncover_species(store, actor=args.actor, permit_slug=args.slug, species_slug=args.species)
        emit(
            {"permit": args.slug, "species": args.species, "covered": False},
            as_json=args.json,
            text=f"{args.slug} no longer covers {args.species}",
        )
        return 0
    if verb == "coverage":
        return emit_list(
            list_coverage(store, permit_slug=args.permit, species_slug=args.species),
            args,
            ["permit_slug", "species_slug", "protected", "max_individuals"],
            "no coverage",
        )
    if verb == "status":
        permit = change_permit_status(
            store, actor=args.actor, slug=args.slug, new_status=args.to, reason=args.reason
        )
        return emit_record(permit, as_json=args.json, text=f"{permit.slug} {permit.status}")
    permit = get_permit(store, args.slug, as_of=_as_of(args))
    return emit_record(
        permit,
        as_json=args.json,
        text=f"{permit.slug} {permit.validity} until {permit.expires_on}",
    )
