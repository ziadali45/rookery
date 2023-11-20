"""Thin command-line layer: parse, call the domain, format, exit.

No business rules live here. Each command area registers its own parser
and handler (``cli_species``, ``cli_enclosures``, ``cli_patients``); this
module owns the top-level parser, the database handle, and the exit-code
contract: 0 answered, 1 negative or partial answer, 2 unusable
input/environment.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from rookery import (
    __version__,
    cli_care,
    cli_enclosures,
    cli_finance,
    cli_patients,
    cli_people,
    cli_release,
    cli_rounds,
    cli_shifts,
    cli_species,
    cli_stock,
)
from rookery.errors import RookeryError
from rookery.render import emit, emit_error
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
    cli_species.register(commands)
    cli_enclosures.register(commands)
    cli_patients.register(commands)
    cli_people.register(commands)
    cli_care.register(commands)
    cli_shifts.register(commands)
    cli_rounds.register(commands)
    cli_release.register(commands)
    cli_finance.register(commands)
    cli_stock.register(commands)
    return parser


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
            return cli_enclosures.run(store, args)
        if args.command == "patient":
            return cli_patients.run(store, args)
        if args.command == "people":
            return cli_people.run(store, args)
        if args.command in ("exam", "care-plan"):
            return cli_care.run(store, args)
        if args.command == "shift":
            return cli_shifts.run(store, args)
        if args.command == "round":
            return cli_rounds.run(store, args)
        if args.command == "release":
            return cli_release.run(store, args)
        if args.command in ("donor", "donate", "cost"):
            return cli_finance.run(store, args)
        if args.command == "stock":
            return cli_stock.run(store, args)
        return cli_species.run(store, args)
    except RookeryError as error:
        emit_error(error.code, error.message, as_json=args.json)
        return error.exit_status
    finally:
        if store is not None:
            store.close()


if __name__ == "__main__":
    sys.exit(main())
