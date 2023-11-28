"""Species commands for the CLI: parse, call the domain, format."""

from __future__ import annotations

import argparse

from rookery.cli_common import SubParsers, add_actor, add_command, add_group
from rookery.render import emit_record, emit_records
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


def register(commands: SubParsers) -> None:
    species_commands = add_group(commands, "species", "manage species profiles")

    add = add_command(species_commands, "add", "add a species profile", actor=True)
    add.add_argument("--name", required=True)
    add.add_argument("--scientific-name", default="")
    add.add_argument("--diet-class", required=True, choices=DIET_CLASSES)
    add.add_argument("--habitat", required=True, choices=HABITATS)
    add.add_argument("--size-class", required=True, choices=SIZE_CLASSES)
    add.add_argument("--protected", action="store_true")
    add.add_argument("--solitary", action="store_true")
    add.add_argument("--release-min-weight-g", type=int, default=None)

    listing = add_command(species_commands, "list", "list species profiles")
    listing.add_argument("--habitat", choices=HABITATS, default=None)
    listing.add_argument("--include-archived", action="store_true")

    show = add_command(species_commands, "show", "show one species profile")
    show.add_argument("slug")

    archive = add_command(species_commands, "archive", "archive a species profile")
    archive.add_argument("slug")
    add_actor(archive)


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
        return emit_record(
            species, as_json=args.json, text=f"added species {species.slug} ({species.name})"
        )
    if args.species_command == "list":
        return emit_records(
            list_species(store, habitat=args.habitat, include_archived=args.include_archived),
            as_json=args.json,
            columns=["slug", "name", "diet_class", "habitat", "size_class", "protected"],
            empty_text="no species yet",
        )
    if args.species_command == "show":
        species = get_species(store, args.slug)
        return emit_record(
            species,
            as_json=args.json,
            text=(
                f"{species.name} ({species.slug})\n"
                f"  diet: {species.diet_class}  habitat: {species.habitat}"
                f"  size: {species.size_class}\n"
                f"  protected: {'yes' if species.protected else 'no'}"
                f"  solitary: {'yes' if species.solitary else 'no'}"
            ),
        )
    species = archive_species(store, actor=args.actor, slug=args.slug)
    return emit_record(species, as_json=args.json, text=f"archived species {species.slug}")
