"""Finance commands for the CLI: parse, call the domain, format.

Amounts arrive as decimal strings and are parsed exactly to cents;
fractional cents are refused by the money parser, never rounded.
"""

from __future__ import annotations

import argparse

from rookery.donors import create_donor, list_donors
from rookery.render import emit_record, emit_records
from rookery.store import Store


def register(commands: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    donor = commands.add_parser("donor", help="manage donors")
    donor_commands = donor.add_subparsers(dest="donor_command", required=True)
    donor_add = donor_commands.add_parser("add", help="add a donor")
    donor_add.add_argument("--actor", required=True)
    donor_add.add_argument("--name", required=True)
    donor_add.add_argument("--email", default="")
    donor_add.add_argument("--notes", default="")
    donor_commands.add_parser("list", help="list donors")


def run(store: Store, args: argparse.Namespace) -> int:
    if args.donor_command == "add":
        donor = create_donor(
            store, actor=args.actor, name=args.name, email=args.email, notes=args.notes
        )
        return emit_record(donor, as_json=args.json, text=f"added donor {donor.slug}")
    return emit_records(
        list_donors(store),
        as_json=args.json,
        columns=["slug", "name", "email"],
        empty_text="no donors yet",
    )
