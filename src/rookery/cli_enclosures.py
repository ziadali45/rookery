"""Enclosure commands for the CLI: parse, call the domain, format."""

from __future__ import annotations

import argparse

from rookery.cli_common import (
    SubParsers,
    add_choice_filter,
    add_command,
    add_group,
    add_required,
    add_slug_command,
    add_status_filter,
    add_to_status,
    emit_list,
    emit_one,
)
from rookery.enclosures import (
    ENCLOSURE_STATUSES,
    change_enclosure_status,
    create_enclosure,
    get_enclosure,
    list_enclosures,
)
from rookery.occupancy import list_occupancy, occupancy_for
from rookery.species import HABITATS
from rookery.store import Store


def register(commands: SubParsers) -> None:
    enclosure_commands = add_group(commands, "enclosure", "manage enclosures")
    add = add_command(enclosure_commands, "add", "add an enclosure", actor=True)
    add_required(add, "--name")
    add.add_argument("--habitat", required=True, choices=HABITATS)
    add.add_argument("--capacity-units", required=True, type=int)
    add.add_argument("--location", default="")
    listing = add_command(enclosure_commands, "list", "list enclosures")
    add_choice_filter(listing, "--habitat", HABITATS)
    add_status_filter(listing, ENCLOSURE_STATUSES)
    add_slug_command(enclosure_commands, "show", "show one enclosure")
    status = add_slug_command(
        enclosure_commands, "status", "move an enclosure to a new status", actor=True
    )
    add_to_status(status, ENCLOSURE_STATUSES)
    occupancy = add_command(
        enclosure_commands, "occupancy", "report enclosure occupancy units and patients"
    )
    occupancy.add_argument("slug", nargs="?", default=None, help="one enclosure slug")


def run(store: Store, args: argparse.Namespace) -> int:
    if args.enclosure_command == "add":
        enclosure = create_enclosure(
            store,
            actor=args.actor,
            name=args.name,
            habitat=args.habitat,
            capacity_units=args.capacity_units,
            location=args.location,
        )
        return emit_one(enclosure, args, f"added enclosure {enclosure.slug} ({enclosure.name})")
    if args.enclosure_command == "list":
        return emit_list(
            list_enclosures(store, habitat=args.habitat, status=args.status),
            args,
            ["slug", "name", "habitat", "capacity_units", "status"],
            "no enclosures yet",
        )
    if args.enclosure_command == "show":
        enclosure = get_enclosure(store, args.slug)
        text = (
            f"{enclosure.name} ({enclosure.slug})\n"
            f"  habitat: {enclosure.habitat}  capacity: {enclosure.capacity_units} units\n"
            f"  status: {enclosure.status}"
        )
        return emit_one(enclosure, args, text)
    if args.enclosure_command == "occupancy":
        if args.slug is not None:
            entry = occupancy_for(store, args.slug)
            text = (
                f"{entry.enclosure_slug}: {entry.occupied_units}/"
                f"{entry.capacity_units} units, {entry.patient_count} patient(s)"
            )
            return emit_one(entry, args, text)
        return emit_list(
            list_occupancy(store),
            args,
            [
                "enclosure_slug",
                "status",
                "occupied_units",
                "capacity_units",
                "free_units",
                "patient_count",
            ],
            "no enclosures yet",
        )
    enclosure = change_enclosure_status(store, actor=args.actor, slug=args.slug, new_status=args.to)
    return emit_one(enclosure, args, f"enclosure {enclosure.slug} is now {enclosure.status}")
