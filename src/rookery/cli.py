"""Thin command-line layer: parse, call the domain, format, exit.

No business rules live here. Each command area registers its own parser
and handler (``cli_species``, ``cli_enclosures``, ``cli_patients``); this
module owns the top-level parser, the database handle, and the exit-code
contract: 0 answered, 1 negative or partial answer, 2 unusable
input/environment.
"""

from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Sequence
from pathlib import Path

from rookery import (
    __version__,
    cli_care,
    cli_clinical,
    cli_enclosures,
    cli_enrichment,
    cli_facility,
    cli_finance,
    cli_incidents,
    cli_intake,
    cli_nutrition,
    cli_operations,
    cli_patients,
    cli_people,
    cli_release,
    cli_reports,
    cli_rounds,
    cli_shifts,
    cli_species,
    cli_stock,
    cli_training,
    cli_transports,
)
from rookery.config import LOG_FORMATS, LOG_LEVELS, resolve_config
from rookery.errors import RookeryError
from rookery.observability import CommandMetrics, configure_logging
from rookery.render import emit, emit_error
from rookery.store import Store

logger = logging.getLogger("rookery.cli")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="rookery",
        description="Operations CLI for a wildlife rehabilitation centre.",
    )
    parser.add_argument("--db", default=None, help="path to the centre database (env ROOKERY_DB)")
    parser.add_argument("--json", action="store_true", help="emit JSON instead of text")
    parser.add_argument(
        "--log-level",
        choices=LOG_LEVELS,
        default=None,
        help="logging level (env ROOKERY_LOG_LEVEL, default WARNING)",
    )
    parser.add_argument(
        "--log-format",
        choices=LOG_FORMATS,
        default=None,
        help="log format on stderr (env ROOKERY_LOG_FORMAT, default text)",
    )
    parser.add_argument("--version", action="version", version=f"rookery {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("init", help="create or migrate the centre database")
    cli_operations.register(commands)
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
    cli_intake.register(commands)
    cli_transports.register(commands)
    cli_facility.register(commands)
    cli_training.register(commands)
    cli_incidents.register(commands)
    cli_reports.register(commands)
    cli_clinical.register(commands)
    cli_nutrition.register(commands)
    cli_enrichment.register(commands)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    status = _dispatch(args)
    CommandMetrics().record(command=str(args.command), exit_status=status)
    return status


def _dispatch(args: argparse.Namespace) -> int:
    try:
        config = resolve_config(db=args.db, log_level=args.log_level, log_format=args.log_format)
    except RookeryError as error:
        emit_error(error.code, error.message, as_json=args.json)
        return error.exit_status
    configure_logging(config)
    store: Store | None = None
    try:
        if args.command == "doctor":
            return cli_operations.run_doctor(config.db, args)
        if args.command == "backup":
            return cli_operations.run_backup(config.db, args)
        if args.command == "restore":
            return cli_operations.run_restore(config.db, args)
        store = Store(Path(config.db))
        if args.command == "init":
            emit(
                {"database": config.db, "schema_version": store.schema_version},
                as_json=args.json,
                text=f"database ready at {config.db} (schema {store.schema_version})",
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
        if args.command == "intake":
            return cli_intake.run(store, args)
        if args.command == "transport":
            return cli_transports.run(store, args)
        if args.command in ("maintenance", "inspect", "clean"):
            return cli_facility.run(store, args)
        if args.command in ("course", "session", "enrol", "volunteer"):
            return cli_training.run(store, args)
        if args.command == "incident":
            return cli_incidents.run(store, args)
        if args.command == "report":
            return cli_reports.run(store, args)
        if args.command in ("lab", "prevention", "behaviour", "timeline"):
            return cli_clinical.run(store, args)
        if args.command == "diet":
            return cli_nutrition.run(store, args)
        if args.command == "enrichment":
            return cli_enrichment.run(store, args)
        if args.command == "audit":
            return cli_operations.run_audit(store, args)
        if args.command == "export":
            return cli_operations.run_export(store, args)
        if args.command == "import":
            return cli_operations.run_import(store, args)
        return cli_species.run(store, args)
    except RookeryError as error:
        logger.warning(
            "command %s failed: %s",
            args.command,
            error.message,
            extra={"command": args.command, "error_code": error.code},
        )
        emit_error(error.code, error.message, as_json=args.json)
        return error.exit_status
    finally:
        if store is not None:
            store.close()


if __name__ == "__main__":
    sys.exit(main())
