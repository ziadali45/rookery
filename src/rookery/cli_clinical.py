"""Clinical-depth commands: laboratory, prevention, behaviour, timeline."""

from __future__ import annotations

import argparse

from rookery.cli_common import SubParsers, add_command, add_group
from rookery.lab_ranges import list_reference_ranges, set_reference_range
from rookery.lab_types import create_lab_test_type, list_lab_test_types
from rookery.render import emit_record, emit_records
from rookery.store import Store


def register(commands: SubParsers) -> None:
    lab = add_group(commands, "lab", "laboratory test types, ranges, and results")
    type_add = add_command(lab, "type-add", "add a laboratory test type", actor=True)
    type_add.add_argument("--name", required=True)
    type_add.add_argument("--unit", required=True)
    add_command(lab, "type-list", "list laboratory test types")
    range_set = add_command(lab, "range-set", "set a species reference range", actor=True)
    range_set.add_argument("--test-type", required=True)
    range_set.add_argument("--species", required=True)
    range_set.add_argument("--low-milli", required=True, type=int)
    range_set.add_argument("--high-milli", required=True, type=int)
    range_list = add_command(lab, "range-list", "list reference ranges")
    range_list.add_argument("--test-type", default=None)


def run(store: Store, args: argparse.Namespace) -> int:
    if args.lab_command == "type-add":
        item = create_lab_test_type(store, actor=args.actor, name=args.name, unit=args.unit)
        return emit_record(
            item, as_json=args.json, text=f"added lab test type {item.slug} ({item.unit})"
        )
    if args.lab_command == "range-set":
        range_item = set_reference_range(
            store,
            actor=args.actor,
            test_type_slug=args.test_type,
            species_slug=args.species,
            low_milli=args.low_milli,
            high_milli=args.high_milli,
        )
        return emit_record(
            range_item,
            as_json=args.json,
            text=f"range for {range_item.test_type_slug}/{range_item.species_slug}:"
            f" {range_item.low_milli}..{range_item.high_milli} milli-units",
        )
    if args.lab_command == "range-list":
        return emit_records(
            list_reference_ranges(store, test_type_slug=args.test_type),
            as_json=args.json,
            columns=["test_type_slug", "species_slug", "low_milli", "high_milli"],
            empty_text="no reference ranges yet",
        )
    return emit_records(
        list_lab_test_types(store),
        as_json=args.json,
        columns=["slug", "name", "unit"],
        empty_text="no lab test types yet",
    )
