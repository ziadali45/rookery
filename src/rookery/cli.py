"""Thin command-line layer: parse, call the domain, format, exit.

No business rules live here. A handler reads parsed arguments, calls one
domain function, and renders its result. Exit codes follow the contract:
0 answered, 1 negative or partial answer, 2 unusable input/environment.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from rookery import __version__
from rookery.enclosures import (
    ENCLOSURE_STATUSES,
    change_enclosure_status,
    create_enclosure,
    get_enclosure,
    list_enclosures,
)
from rookery.errors import RookeryError
from rookery.render import emit, emit_error, emit_rows
from rookery.species import (
    DIET_CLASSES,
    HABITATS,
    SIZE_CLASSES,
    archive_species,
    create_species,
    get_species,
    list_species,
)
from rookery.store import Store


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="rookery",
        description="Operations CLI for a wildlife rehabilitation centre.",
    )
    parser.add_argument("--db", default="rookery.db", help="path to the centre database")
    parser.add_argument("--json", action="store_true", help="emit JSON instead of text")
    parser.add_argument("--version", action="version", version=f"rookery {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("init", help="create or migrate the centre database")

    species = commands.add_parser("species", help="manage species profiles")
    species_commands = species.add_subparsers(dest="species_command", required=True)

    add = species_commands.add_parser("add", help="add a species profile")
    add.add_argument("--actor", required=True, help="name recorded in the audit trail")
    add.add_argument("--name", required=True)
    add.add_argument("--scientific-name", default="")
    add.add_argument("--diet-class", required=True, choices=DIET_CLASSES)
    add.add_argument("--habitat", required=True, choices=HABITATS)
    add.add_argument("--size-class", required=True, choices=SIZE_CLASSES)
    add.add_argument("--protected", action="store_true")
    add.add_argument("--solitary", action="store_true")
    add.add_argument("--release-min-weight-g", type=int, default=None)

    listing = species_commands.add_parser("list", help="list species profiles")
    listing.add_argument("--habitat", choices=HABITATS, default=None)
    listing.add_argument("--include-archived", action="store_true")

    show = species_commands.add_parser("show", help="show one species profile")
    show.add_argument("slug")

    archive = species_commands.add_parser("archive", help="archive a species profile")
    archive.add_argument("slug")
    archive.add_argument("--actor", required=True)

    enclosure = commands.add_parser("enclosure", help="manage enclosures")
    enclosure_commands = enclosure.add_subparsers(dest="enclosure_command", required=True)

    enclosure_add = enclosure_commands.add_parser("add", help="add an enclosure")
    enclosure_add.add_argument("--actor", required=True)
    enclosure_add.add_argument("--name", required=True)
    enclosure_add.add_argument("--habitat", required=True, choices=HABITATS)
    enclosure_add.add_argument("--capacity-units", required=True, type=int)
    enclosure_add.add_argument("--location", default="")

    enclosure_list = enclosure_commands.add_parser("list", help="list enclosures")
    enclosure_list.add_argument("--habitat", choices=HABITATS, default=None)
    enclosure_list.add_argument("--status", choices=ENCLOSURE_STATUSES, default=None)

    enclosure_show = enclosure_commands.add_parser("show", help="show one enclosure")
    enclosure_show.add_argument("slug")

    enclosure_status = enclosure_commands.add_parser(
        "status", help="move an enclosure to a new status"
    )
    enclosure_status.add_argument("slug")
    enclosure_status.add_argument("--actor", required=True)
    enclosure_status.add_argument("--to", required=True, choices=ENCLOSURE_STATUSES)

    return parser


def _run_species(store: Store, args: argparse.Namespace) -> int:
    if args.species_command == "add":
        species = create_species(
            store,
            actor=args.actor,
            name=args.name,
            scientific_name=args.scientific_name,
            diet_class=args.diet_class,
            habitat=args.habitat,
            size_class=args.size_class,
            protected=args.protected,
            solitary=args.solitary,
            release_min_weight_g=args.release_min_weight_g,
        )
        emit(
            species.to_dict(),
            as_json=args.json,
            text=f"added species {species.slug} ({species.name})",
        )
        return 0
    if args.species_command == "list":
        rows = [
            species.to_dict()
            for species in list_species(
                store, habitat=args.habitat, include_archived=args.include_archived
            )
        ]
        emit_rows(
            rows,
            as_json=args.json,
            columns=["slug", "name", "diet_class", "habitat", "size_class", "protected"],
            empty_text="no species yet",
        )
        return 0
    if args.species_command == "show":
        species = get_species(store, args.slug)
        emit(
            species.to_dict(),
            as_json=args.json,
            text=(
                f"{species.name} ({species.slug})\n"
                f"  diet: {species.diet_class}  habitat: {species.habitat}"
                f"  size: {species.size_class}\n"
                f"  protected: {'yes' if species.protected else 'no'}"
                f"  solitary: {'yes' if species.solitary else 'no'}"
            ),
        )
        return 0
    species = archive_species(store, actor=args.actor, slug=args.slug)
    emit(species.to_dict(), as_json=args.json, text=f"archived species {species.slug}")
    return 0


def _run_enclosure(store: Store, args: argparse.Namespace) -> int:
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
                f"  habitat: {enclosure.habitat}  capacity: {enclosure.capacity_units} units"
                f"  status: {enclosure.status}"
            ),
        )
        return 0
    enclosure = change_enclosure_status(store, actor=args.actor, slug=args.slug, new_status=args.to)
    emit(
        enclosure.to_dict(),
        as_json=args.json,
        text=f"enclosure {enclosure.slug} is now {enclosure.status}",
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    store: Store | None = None
    try:
        store = Store(Path(args.db))
        if args.command == "init":
            emit(
                {"database": args.db, "schema_version": store.schema_version},
                as_json=args.json,
                text=f"database ready at {args.db} (schema {store.schema_version})",
            )
            return 0
        if args.command == "enclosure":
            return _run_enclosure(store, args)
        return _run_species(store, args)
    except RookeryError as error:
        emit_error(error.code, error.message, as_json=args.json)
        return error.exit_status
    finally:
        if store is not None:
            store.close()


if __name__ == "__main__":
    sys.exit(main())
