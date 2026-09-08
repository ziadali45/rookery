"""Species commands for the CLI: parse, call the domain, format."""

from __future__ import annotations

import argparse

from rookery.render import emit, emit_rows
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


def register(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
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


def run(store: Store, args: argparse.Namespace) -> int:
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
        return 0 if rows else 1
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
