"""Enclosure commands for the CLI: parse, call the domain, format."""

from __future__ import annotations

import argparse

from rookery.enclosures import (
    ENCLOSURE_STATUSES,
    change_enclosure_status,
    create_enclosure,
    get_enclosure,
    list_enclosures,
)
from rookery.occupancy import list_occupancy, occupancy_for
from rookery.render import emit, emit_rows
from rookery.species import HABITATS
from rookery.store import Store


def register(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    enclosure = commands.add_parser("enclosure", help="manage enclosures")
    enclosure_commands = enclosure.add_subparsers(dest="enclosure_command", required=True)

    add = enclosure_commands.add_parser("add", help="add an enclosure")
    add.add_argument("--actor", required=True)
    add.add_argument("--name", required=True)
    add.add_argument("--habitat", required=True, choices=HABITATS)
    add.add_argument("--capacity-units", required=True, type=int)
    add.add_argument("--location", default="")

    listing = enclosure_commands.add_parser("list", help="list enclosures")
    listing.add_argument("--habitat", choices=HABITATS, default=None)
    listing.add_argument("--status", choices=ENCLOSURE_STATUSES, default=None)

    show = enclosure_commands.add_parser("show", help="show one enclosure")
    show.add_argument("slug")

    status = enclosure_commands.add_parser("status", help="move an enclosure to a new status")
    status.add_argument("slug")
    status.add_argument("--actor", required=True)
    status.add_argument("--to", required=True, choices=ENCLOSURE_STATUSES)

    occupancy = enclosure_commands.add_parser(
        "occupancy", help="report enclosure occupancy units and patients"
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
        emit(
            enclosure.to_dict(),
            as_json=args.json,
            text=f"added enclosure {enclosure.slug} ({enclosure.name})",
        )
        return 0
    if args.enclosure_command == "list":
        rows = [
            enclosure.to_dict()
            for enclosure in list_enclosures(store, habitat=args.habitat, status=args.status)
        ]
        emit_rows(
            rows,
            as_json=args.json,
            columns=["slug", "name", "habitat", "capacity_units", "status"],
            empty_text="no enclosures yet",
        )
        return 0 if rows else 1
    if args.enclosure_command == "show":
        enclosure = get_enclosure(store, args.slug)
        emit(
            enclosure.to_dict(),
            as_json=args.json,
            text=(
                f"{enclosure.name} ({enclosure.slug})\n"
                f"  habitat: {enclosure.habitat}  capacity: {enclosure.capacity_units} units\n"
                f"  status: {enclosure.status}"
            ),
        )
        return 0
    if args.enclosure_command == "occupancy":
        if args.slug is not None:
            entry = occupancy_for(store, args.slug)
            emit(
                entry.to_dict(),
                as_json=args.json,
                text=(
                    f"{entry.enclosure_slug}: {entry.occupied_units}/"
                    f"{entry.capacity_units} units, {entry.patient_count} patient(s)"
                ),
            )
            return 0
        rows = [entry.to_dict() for entry in list_occupancy(store)]
        emit_rows(
            rows,
            as_json=args.json,
            columns=[
                "enclosure_slug",
                "status",
                "occupied_units",
                "capacity_units",
                "free_units",
                "patient_count",
            ],
            empty_text="no enclosures yet",
        )
        return 0 if rows else 1
    enclosure = change_enclosure_status(store, actor=args.actor, slug=args.slug, new_status=args.to)
    emit(
        enclosure.to_dict(),
        as_json=args.json,
        text=f"enclosure {enclosure.slug} is now {enclosure.status}",
    )
    return 0
