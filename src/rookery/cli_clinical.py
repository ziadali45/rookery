"""Clinical-depth commands: laboratory, prevention, behaviour, timeline."""

from __future__ import annotations

import argparse

from rookery.cli_common import SubParsers, add_command, add_group
from rookery.lab_types import create_lab_test_type, list_lab_test_types
from rookery.render import emit_record, emit_records
from rookery.store import Store


def register(commands: SubParsers) -> None:
    lab = add_group(commands, "lab", "laboratory test types, ranges, and results")
    type_add = add_command(lab, "type-add", "add a laboratory test type", actor=True)
    type_add.add_argument("--name", required=True)
    type_add.add_argument("--unit", required=True)
    add_command(lab, "type-list", "list laboratory test types")


def run(store: Store, args: argparse.Namespace) -> int:
    if args.lab_command == "type-add":
        item = create_lab_test_type(store, actor=args.actor, name=args.name, unit=args.unit)
        return emit_record(
            item, as_json=args.json, text=f"added lab test type {item.slug} ({item.unit})"
        )
    return emit_records(
        list_lab_test_types(store),
        as_json=args.json,
        columns=["slug", "name", "unit"],
        empty_text="no lab test types yet",
    )
