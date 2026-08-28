"""Reporting-pack commands."""

from __future__ import annotations

import argparse

from rookery.cli_common import (
    SubParsers,
    add_choice_filter,
    add_command,
    add_group,
    add_notes,
    add_required,
    add_slug_command,
    add_status_filter,
    add_to_status,
    emit_list,
    emit_one,
)
from rookery.report_packs import (
    PACK_KINDS,
    PACK_STATUSES,
    change_pack_status,
    create_pack,
    get_pack,
    list_packs,
)
from rookery.store import Store
from rookery.validation import parse_date


def register(subparsers: SubParsers) -> None:
    group = add_group(subparsers, "reporting", "annual reporting packs")
    add = add_command(group, "pack-add", "start a reporting pack", actor=True)
    add_required(add, "--name", "--period-start", "--period-end", "--due-on")
    add.add_argument("--kind", required=True, choices=PACK_KINDS)
    add_notes(add)
    listing = add_command(group, "pack-list", "list reporting packs")
    add_status_filter(listing, PACK_STATUSES)
    add_choice_filter(listing, "--kind", PACK_KINDS)
    add_slug_command(group, "pack-show", "show one reporting pack")
    status = add_slug_command(group, "pack-status", "move a pack along its flow", actor=True)
    add_to_status(status, PACK_STATUSES)


def run(store: Store, args: argparse.Namespace) -> int:
    verb = args.reporting_command
    if verb == "pack-add":
        pack = create_pack(
            store,
            actor=args.actor,
            name=args.name,
            kind=args.kind,
            period_start=parse_date(args.period_start, field="period-start"),
            period_end=parse_date(args.period_end, field="period-end"),
            due_on=parse_date(args.due_on, field="due-on"),
            notes=args.notes,
        )
        return emit_one(pack, args, f"pack {pack.slug} {pack.kind} due {pack.due_on}")
    if verb == "pack-list":
        packs = list_packs(store, status=args.status, kind=args.kind)
        columns = ["slug", "name", "kind", "due_on", "status"]
        return emit_list(packs, args, columns, "no reporting packs")
    if verb == "pack-show":
        pack = get_pack(store, args.slug)
        return emit_one(pack, args, f"{pack.slug} {pack.name} {pack.status}")
    pack = change_pack_status(store, actor=args.actor, slug=args.slug, new_status=args.to)
    return emit_one(pack, args, f"pack {pack.slug} {pack.status}")
